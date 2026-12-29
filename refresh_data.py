#!/usr/bin/env python3
"""
Refresh actor filmography data from TMDb API v4 (Read Access Token).
Fast, accurate, complete. Requires TMDB_READ_TOKEN env var or ~/.tmdb_token file.

Usage: python3 refresh_data.py [actor_slug ...]
  No args = refresh all actors in data/actors.json
"""

import json
import re
import sys
import os
import time
import urllib.request
import urllib.error
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

# Keywords to exclude (talk shows, documentaries, behind-the-scenes)
EXCLUDE_TITLE_PATTERNS = [
    'made in hollywood', 'cbs fall first look', 'slugfest', 'home invasion',
    'the twilight zone', "here's how it was", 'browncoats unite',
    'done the impossible', 'sessão de terapia', 'session of therapy',
]

# Genres to exclude entirely (talk, news, reality-TV variants that are just appearances)
EXCLUDE_GENRE_IDS = {9648, 10764, 10767}  # Documentary, Talk, News (TV) - but keep if actor is main cast


def get_token():
    """Get TMDb token from env or file."""
    token = os.environ.get('TMDB_READ_TOKEN')
    if token:
        return token.strip()
    token_path = os.path.expanduser('~/.tmdb_token')
    if os.path.exists(token_path):
        with open(token_path) as f:
            return f.read().strip()
    raise RuntimeError("No TMDb token found. Set TMDB_READ_TOKEN env var or create ~/.tmdb_token")


def tmdb_get(path, token, params=None):
    """Make a TMDb API request."""
    url = f"https://api.themoviedb.org/3{path}"
    if params:
        qs = '&'.join(f"{k}={urllib.parse.quote(str(v))}" for k, v in params.items())
        url += '?' + qs
    req = urllib.request.Request(url, headers={
        'Authorization': f'Bearer {token}',
        'accept': 'application/json',
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code == 429:
            time.sleep(2)
            return tmdb_get(path, token, params)
        print(f"  ! API error {e.code} for {path}: {e.read().decode()[:100]}")
        return None
    except Exception as e:
        print(f"  ! Request failed for {path}: {e}")
        return None


def fetch_person_credits(tmdb_id, token):
    """Fetch all movie + TV credits for a person."""
    movies = []
    tv = []
    
    # Movie credits
    for page in range(1, 10):
        data = tmdb_get(f"/person/{tmdb_id}/movie_credits", token, {'language': 'en-US', 'page': page})
        if not data or not data.get('cast'):
            break
        movies.extend(data['cast'])
        if page >= data.get('total_pages', 1):
            break
        time.sleep(0.3)
    
    # TV credits
    for page in range(1, 10):
        data = tmdb_get(f"/person/{tmdb_id}/tv_credits", token, {'language': 'en-US', 'page': page})
        if not data or not data.get('cast'):
            break
        tv.extend(data['cast'])
        if page >= data.get('total_pages', 1):
            break
        time.sleep(0.3)
    
    return movies, tv


def should_exclude(credit, media_type):
    """Check if a credit should be excluded."""
    title = (credit.get('title') or credit.get('name') or '').lower()
    
    # Exclude known talk/show patterns
    for pat in EXCLUDE_TITLE_PATTERNS:
        if pat in title:
            return True
    
    # For TV: exclude if episode_count < 3 (guest spots)
    if media_type == 'tv':
        ep_count = credit.get('episode_count')
        if ep_count is not None and ep_count < 3:
            return True
    
    # Exclude "Self" appearances in TV
    character = (credit.get('character') or '').lower()
    if media_type == 'tv' and ('self' == character.strip() or 'herself' in character):
        return True
    
    return False


def fetch_detail(tmdb_id, media_type, token):
    """Fetch movie/TV detail: poster, overview, genres."""
    endpoint = f"/{'movie' if media_type == 'movie' else 'tv'}/{tmdb_id}"
    data = tmdb_get(endpoint, token, {'language': 'en-US'})
    if not data:
        return {}
    
    result = {}
    poster_path = data.get('poster_path')
    if poster_path:
        result['poster'] = f"https://media.themoviedb.org/t/p/w300_and_h450_face{poster_path}"
        backdrop_path = data.get('backdrop_path') or poster_path
        result['backdrop'] = f"https://media.themoviedb.org/t/p/w780{backdrop_path}"
    
    result['overview'] = data.get('overview') or ''
    result['genres'] = [g['name'] for g in data.get('genres', [])]
    return result


def build_entry(credit, media_type, detail, token):
    """Build a data entry from API credit + detail."""
    title = credit.get('title') or credit.get('name') or ''
    year_str = credit.get('release_date') or credit.get('first_air_date') or ''
    year = int(year_str[:4]) if year_str and len(year_str) >= 4 and year_str[:4].isdigit() else None
    
    character = credit.get('character') or ''
    ep_count = credit.get('episode_count')
    if media_type == 'tv' and ep_count:
        role = f"{ep_count} episodes as {character}" if character else f"{ep_count} episodes"
    else:
        role = f"as {character}" if character else ''
    
    entry = {
        'year': year,
        'title_en': title,
        'title': f"{title} ({year})" if year else title,
        'role': role,
        'type': media_type,
        'tmdbPath': f"/{'movie' if media_type == 'movie' else 'tv'}/{credit['id']}-{(title.lower().replace(' ', '-').replace(':', '').replace(chr(39), ''))[:40]}",
        'poster': detail.get('poster', ''),
        'backdrop': detail.get('backdrop', ''),
        'overview': detail.get('overview', ''),
        'genres': detail.get('genres', []),
        'status': detail.get('status', ''),
        'released': detail.get('released', False),
    }
    return entry


def refresh_actor(slug, actor_data, token):
    """Refresh a single actor's data. Returns True on success."""
    person = actor_data.get('person', {})
    tmdb_id = person.get('tmdb_id')
    if not tmdb_id:
        print(f"! No tmdb_id for {slug}, skipping")
        return False
    
    print("\n" + "=" * 60)
    print(f"Refreshing: {person.get('name', slug)} (TMDb ID: {tmdb_id})")
    print(f"{'=' * 60}")
    
    # Fetch all credits via API
    raw_movies, raw_tv = fetch_person_credits(tmdb_id, token)
    print(f"  API returned: {len(raw_movies)} movie credits, {len(raw_tv)} TV credits")
    
    # Filter and deduplicate
    def filter_credits(credits, media_type):
        seen = {}
        for c in credits:
            if should_exclude(c, media_type):
                continue
            cid = c.get('id')
            if not cid:
                continue
            # Keep highest-year version if duplicate
            existing = seen.get(cid)
            if existing is None:
                seen[cid] = c
            else:
                old_date = existing.get('release_date') or existing.get('first_air_date') or ''
                new_date = c.get('release_date') or c.get('first_air_date') or ''
                if new_date > old_date:
                    seen[cid] = c
        return list(seen.values())
    
    movies = filter_credits(raw_movies, 'movie')
    tv = filter_credits(raw_tv, 'tv')
    print(f"  After filtering: {len(movies)} movies, {len(tv)} TV")
    
    # Compare with existing data (by tmdb id embedded in tmdbPath)
    existing_ids = set()
    for m in actor_data.get('movies', []):
        path = m.get('tmdbPath', '')
        id_match = re.search(r'/(?:movie|tv)/(\d+)', path)
        if id_match:
            existing_ids.add(int(id_match.group(1)))
    for t in actor_data.get('tvShows', []):
        path = t.get('tmdbPath', '')
        id_match = re.search(r'/(?:movie|tv)/(\d+)', path)
        if id_match:
            existing_ids.add(int(id_match.group(1)))
    
    new_movies = [m for m in movies if m['id'] not in existing_ids]
    new_tv = [t for t in tv if t['id'] not in existing_ids]
    print(f"  New to add: {len(new_movies)} movies, {len(new_tv)} TV")
    
    if not new_movies and not new_tv:
        print("  ✓ Already up to date!")
        actor_data['lastUpdated'] = datetime.now().strftime('%Y-%m-%d')
        return True
    
    # Fetch details + build entries for new items
    added = 0
    all_new = [(m, 'movie') for m in new_movies] + [(t, 'tv') for t in new_tv]
    for i, (credit, media_type) in enumerate(all_new):
        title = credit.get('title') or credit.get('name') or '?'
        year = (credit.get('release_date') or credit.get('first_air_date') or '?')[:4]
        print(f"  [{i+1}/{len(all_new)}] {title} ({year})...")
        
        detail = fetch_detail(credit['id'], media_type, token)
        time.sleep(0.3)
        
        entry = build_entry(credit, media_type, detail, token)
        if media_type == 'movie':
            actor_data['movies'].append(entry)
        else:
            actor_data['tvShows'].append(entry)
        added += 1
        print("    ✓ Added")
    
    # Sort by year descending
    actor_data['movies'].sort(key=lambda x: x.get('year') or 0, reverse=True)
    actor_data['tvShows'].sort(key=lambda x: x.get('year') or 0, reverse=True)
    actor_data['lastUpdated'] = datetime.now().strftime('%Y-%m-%d')
    
    print(f"  ✓ Added {added} new titles. "
          f"Total: {len(actor_data['movies'])} movies + {len(actor_data['tvShows'])} TV")
    return True


def update_actor_index():
    """Rebuild data/actors.json counts from individual actor files."""
    actors_file = os.path.join(DATA_DIR, 'actors.json')
    with open(actors_file, 'r', encoding='utf-8') as f:
        index = json.load(f)
    
    for actor_entry in index.get('actors', []):
        slug = actor_entry.get('slug')
        data_file = os.path.join(DATA_DIR, f'{slug}.json')
        if not os.path.exists(data_file):
            continue
        with open(data_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        actor_entry['movieCount'] = len(data.get('movies', []))
        actor_entry['tvCount'] = len(data.get('tvShows', []))
        actor_entry['lastUpdated'] = data.get('lastUpdated', '')
    
    with open(actors_file, 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    print("\n✓ Updated data/actors.json")


def main():
    args = sys.argv[1:]
    token = get_token()
    
    actors_file = os.path.join(DATA_DIR, 'actors.json')
    with open(actors_file, 'r', encoding='utf-8') as f:
        index = json.load(f)
    
    all_actors = index.get('actors', [])
    if args:
        targets = [a for a in all_actors if a.get('slug') in args]
        if not targets:
            print(f"No matching actors for: {args}")
            sys.exit(1)
    else:
        targets = all_actors
    
    print(f"Actors to refresh: {len(targets)}")
    
    refreshed = 0
    for actor_entry in targets:
        slug = actor_entry.get('slug')
        if not slug:
            continue
        data_file = os.path.join(DATA_DIR, f'{slug}.json')
        if not os.path.exists(data_file):
            print(f"! Missing data file for {slug}, skipping")
            continue
        
        with open(data_file, 'r', encoding='utf-8') as f:
            actor_data = json.load(f)
        
        if refresh_actor(slug, actor_data, token):
            with open(data_file, 'w', encoding='utf-8') as f:
                json.dump(actor_data, f, ensure_ascii=False, indent=2)
            refreshed += 1
    
    update_actor_index()
    
    print("\n" + "=" * 60)
    print(f"Done! Refreshed {refreshed}/{len(targets)} actors")
    print(f"{'=' * 60}")


if __name__ == '__main__':
    import urllib.parse
    main()
