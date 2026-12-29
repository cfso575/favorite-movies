#!/usr/bin/env python3
"""
Actor page generator for the favorite-movies site.

Usage:
    python generate_actor.py <data-file.json>

Reads an actor data JSON (see data/anne-hathaway.json for format) and writes
actor/<slug>.html — a standalone dark-themed filmography page with search,
filter, sort, and detail overlay. Also updates data/actors.json index.

To add a new actor:
    1. Create data/<slug>.json following the schema below.
    2. Run: python generate_actor.py data/<slug>.json
    3. Commit & push. The homepage picks up the new actor automatically.

Data schema (data/<slug>.json):
{
  "slug": "emma-stone",
  "person": {"name": "Emma Stone", "name_zh": "艾玛·斯通", "tmdb_id": 5062, "bio": "...", "profile": "https://image.tmdb.org/...jpg"},
  "lastUpdated": "2026-12-29",
  "movies": [ {title_en, year(int), role, overview, poster, backdrop, genres[], type:"movie", tmdbPath}, ... ],
  "tvShows": [ ... same shape, type:"tv" ... ]
}
"""
import json
import os
import sys

GENRE_MAP = {
    'Action': '动作', 'Adventure': '冒险', 'Animation': '动画', 'Comedy': '喜剧',
    'Crime': '犯罪', 'Documentary': '纪录片', 'Drama': '剧情', 'Family': '家庭',
    'Fantasy': '奇幻', 'History': '历史', 'Horror': '恐怖', 'Music': '音乐',
    'Mystery': '悬疑', 'Romance': '爱情', 'Science Fiction': '科幻', 'TV Movie': '电视电影',
    'Thriller': '惊悚', 'War': '战争', 'Western': '西部'
}


def zh_genre(g):
    return GENRE_MAP.get(g, g)


def build_page(actor):
    slug = actor['slug']
    person = actor['person']
    movies = actor['movies']
    tv_shows = actor['tvShows']
    last_updated = actor.get('lastUpdated', '')

    # Count released/unreleased
    all_works = movies + tv_shows
    released_count = sum(1 for m in all_works if m.get('released', False))
    unreleased_count = len(all_works) - released_count

    # Build card HTML for movies and tv
    def make_card(m, is_tv=False):
        title = m['title_en']
        year = m['year'] if isinstance(m['year'], int) else '待定'
        role = m['role']
        poster = m['poster']
        overview = m['overview']
        genres_attr = ','.join(m.get('genres', []))
        genres_zh = ', '.join(zh_genre(g) for g in m.get('genres', []))
        badge = '电视剧' if is_tv else '电影'
        type_class = 'tv' if is_tv else 'movie'
        path = m['tmdbPath']
        released = m.get('released', False)
        released_attr = 'true' if released else 'false'
        unreleased_badge = '' if released else '<span class="badge-unreleased">未发行</span>'
        return f'''    <div class="card" data-type="{type_class}" data-year="{year}" data-genres="{genres_attr}" data-path="{path}" data-released="{released_attr}">
      <div class="card-poster">
        <img src="{poster}" alt="{title}" loading="lazy">
        <span class="badge">{badge}</span>
        {unreleased_badge}
      </div>
      <div class="card-body">
        <h3 class="card-title">{title}</h3>
        <p class="card-meta">{year} · {genres_zh}</p>
        <p class="card-role">饰 {role}</p>
      </div>
    </div>'''

    movie_cards = '\n'.join(make_card(m) for m in movies)
    tv_cards = '\n'.join(make_card(m, True) for m in tv_shows)

    years = sorted(set(m['year'] for m in movies if isinstance(m['year'], int)) |
                   set(t['year'] for t in tv_shows if isinstance(t['year'], int)), reverse=True)
    year_options = ''.join(f'<option value="{y}">{y}</option>' for y in years)

    all_genres = set()
    for m in movies + tv_shows:
        for g in m.get('genres', []):
            all_genres.add(g)
    genre_options = ''.join(f'<option value="{g}">{zh_genre(g)}</option>' for g in sorted(all_genres))

    # Detail data for the overlay (lazy-loaded from embedded JSON)
    detail_data = []
    for m in movies + tv_shows:
        detail_data.append({
            'path': m['tmdbPath'],
            'title': m['title_en'],
            'year': m['year'] if isinstance(m['year'], int) else '待定',
            'role': m['role'],
            'overview': m['overview'],
            'poster': m['poster'],
            'backdrop': m.get('backdrop', m['poster']),
            'genres': [zh_genre(g) for g in m.get('genres', [])],
            'type': '电视剧' if m['type'] == 'tv' else '电影',
            'tmdbUrl': "https://www.themoviedb.org" + m['tmdbPath']
        })
    detail_json = json.dumps(detail_data, ensure_ascii=False)

    name = person['name']
    name_zh = person.get('name_zh', name)
    bio = person.get('bio', '')
    total = len(movies) + len(tv_shows)

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{name_zh}作品集 | {name} Filmography</title>
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<meta http-equiv="Pragma" content="no-cache">
<meta http-equiv="Expires" content="0">
<style>
  :root {{
    --bg-primary: #0d0d0f; --bg-secondary: #16161a; --bg-card: #1c1c22;
    --text-primary: #e8e8ed; --text-secondary: #9a9aab; --text-muted: #6b6b7b;
    --accent: #c9a84c; --accent-dim: #8a7535; --border: #2a2a35;
    --radius: 12px; --shadow: 0 4px 24px rgba(0,0,0,0.5);
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; background: var(--bg-primary); color: var(--text-primary); line-height: 1.6; min-height: 100vh; }}
  .back-link {{ display: inline-block; margin: 20px 20px 0; color: var(--accent); text-decoration: none; font-size: 0.9rem; }}
  .back-link:hover {{ text-decoration: underline; }}
  .header {{ background: linear-gradient(180deg, #1a1a24 0%, var(--bg-primary) 100%); padding: 40px 20px 40px; text-align: center; border-bottom: 1px solid var(--border); }}
  .header h1 {{ font-size: 2.5rem; font-weight: 700; background: linear-gradient(135deg, var(--accent), #f0d78c); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; margin-bottom: 8px; }}
  .header .subtitle {{ color: var(--text-secondary); font-size: 1.1rem; }}
  .header .bio {{ max-width: 700px; margin: 16px auto 0; color: var(--text-muted); font-size: 0.95rem; line-height: 1.7; }}
  .header .stats {{ margin-top: 16px; display: flex; justify-content: center; gap: 24px; flex-wrap: wrap; }}
  .header .stat {{ background: var(--bg-card); padding: 8px 20px; border-radius: 20px; font-size: 0.9rem; border: 1px solid var(--border); }}
  .header .stat strong {{ color: var(--accent); }}
  .toolbar {{ position: sticky; top: 0; z-index: 100; background: var(--bg-secondary); border-bottom: 1px solid var(--border); padding: 16px 20px; display: flex; gap: 12px; align-items: center; flex-wrap: wrap; backdrop-filter: blur(12px); }}
  .toolbar input[type="text"] {{ flex: 1; min-width: 200px; padding: 10px 16px; border-radius: 8px; border: 1px solid var(--border); background: var(--bg-card); color: var(--text-primary); font-size: 0.95rem; outline: none; }}
  .toolbar input[type="text"]:focus {{ border-color: var(--accent); }}
  .toolbar select {{ padding: 10px 14px; border-radius: 8px; border: 1px solid var(--border); background: var(--bg-card); color: var(--text-primary); font-size: 0.9rem; cursor: pointer; outline: none; }}
  .toolbar .btn {{ padding: 10px 18px; border-radius: 8px; border: 1px solid var(--accent-dim); background: transparent; color: var(--accent); cursor: pointer; font-size: 0.9rem; transition: all 0.2s; white-space: nowrap; }}
  .toolbar .btn:hover {{ background: var(--accent); color: var(--bg-primary); }}
  .section-header {{ padding: 30px 20px 10px; max-width: 1400px; margin: 0 auto; }}
  .section-header h2 {{ font-size: 1.5rem; color: var(--accent); display: flex; align-items: center; gap: 10px; }}
  .section-header h2::after {{ content: ""; flex: 1; height: 1px; background: var(--border); }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 20px; padding: 20px; max-width: 1400px; margin: 0 auto; }}
  .card {{ background: var(--bg-card); border-radius: var(--radius); overflow: hidden; border: 1px solid var(--border); transition: box-shadow 0.25s, border-color 0.25s; cursor: pointer; position: relative; }}
  .card:hover {{ box-shadow: var(--shadow); border-color: var(--accent-dim); }}
  .card.hidden {{ display: none; }}
  .card-poster {{ position: relative; aspect-ratio: 2/3; overflow: hidden; background: #222; }}
  .card-poster img {{ width: 100%; height: 100%; object-fit: cover; transition: transform 0.4s; }}
  .card:hover .card-poster img {{ transform: scale(1.05); }}
  .badge {{ position: absolute; top: 8px; right: 8px; background: rgba(0,0,0,0.7); color: var(--accent); padding: 3px 10px; border-radius: 12px; font-size: 0.75rem; font-weight: 600; backdrop-filter: blur(4px); }}
  .badge-unreleased {{ position: absolute; top: 8px; left: 8px; background: rgba(200,50,50,0.85); color: #fff; padding: 3px 10px; border-radius: 12px; font-size: 0.75rem; font-weight: 600; backdrop-filter: blur(4px); }}
  .card-body {{ padding: 12px 14px; }}
  .card-title {{ font-size: 0.95rem; font-weight: 600; margin-bottom: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .card-meta {{ color: var(--text-muted); font-size: 0.8rem; }}
  .card-role {{ color: var(--accent-dim); font-size: 0.8rem; margin-top: 2px; }}
  /* Global Detail Overlay */
  .detail-overlay {{ position: fixed; inset: 0; z-index: 2000; background: var(--bg-primary); overflow-y: auto; animation: slideUp 0.3s ease; }}
  @keyframes slideUp {{ from {{ transform: translateY(100%); }} to {{ transform: translateY(0); }} }}
  .detail-overlay .detail-backdrop {{ height: 40vh; background-size: cover; background-position: center top; position: relative; }}
  .detail-overlay .detail-backdrop-overlay {{ position: absolute; inset: 0; background: linear-gradient(0deg, var(--bg-primary) 0%, transparent 60%); }}
  .detail-overlay .detail-content {{ max-width: 800px; margin: -80px auto 0; padding: 30px 20px 60px; position: relative; z-index: 1; }}
  .detail-overlay .detail-content h2 {{ font-size: 2rem; margin-bottom: 8px; }}
  .detail-overlay .detail-year {{ color: var(--text-muted); font-weight: 400; }}
  .detail-overlay .detail-role {{ color: var(--accent); font-size: 1.1rem; margin-bottom: 16px; }}
  .detail-overlay .detail-tags {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 20px; }}
  .tag {{ padding: 4px 12px; border-radius: 16px; font-size: 0.8rem; background: var(--bg-card); border: 1px solid var(--border); }}
  .genre-tag {{ border-color: var(--accent-dim); color: var(--accent); }}
  .detail-overlay .detail-overview {{ color: var(--text-secondary); font-size: 1.05rem; line-height: 1.8; margin-bottom: 24px; }}
  .detail-overlay .tmdb-link {{ display: inline-block; color: var(--accent); text-decoration: none; padding: 10px 20px; border: 1px solid var(--accent-dim); border-radius: 8px; transition: all 0.2s; margin-right: 12px; }}
  .detail-overlay .tmdb-link:hover {{ background: var(--accent); color: var(--bg-primary); }}
  .detail-overlay .close-detail-btn {{ padding: 10px 20px; border: 1px solid var(--border); background: var(--bg-card); color: var(--text-primary); border-radius: 8px; cursor: pointer; font-size: 0.95rem; }}
  .detail-overlay .close-detail-btn:hover {{ border-color: var(--accent); }}
  .detail-overlay .detail-close {{ position: absolute; top: 16px; right: 16px; width: 40px; height: 40px; border-radius: 50%; border: 1px solid var(--border); background: rgba(0,0,0,0.6); color: var(--text-primary); font-size: 1.4rem; cursor: pointer; z-index: 10; line-height: 1; }}
  .detail-overlay .detail-close:hover {{ border-color: var(--accent); color: var(--accent); }}
  .footer {{ text-align: center; padding: 40px 20px; color: var(--text-muted); font-size: 0.85rem; border-top: 1px solid var(--border); }}
  @media (max-width: 768px) {{
    .header h1 {{ font-size: 1.8rem; }}
    .grid {{ grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 12px; padding: 12px; }}
    .toolbar {{ padding: 12px; }}
    .toolbar input[type="text"] {{ min-width: 120px; }}
    .detail-overlay .detail-content h2 {{ font-size: 1.5rem; }}
  }}
</style>
</head>
<body>

<a href="../index.html" class="back-link">← 返回演员列表</a>

<header class="header">
  <h1>{name_zh}</h1>
  <p class="subtitle">{name} · 完整作品集</p>
  {'<p class="bio">' + bio + '</p>' if bio else ''}
  <div class="stats">
    <span class="stat"><strong>{len(movies)}</strong> 部电影</span>
    <span class="stat"><strong>{len(tv_shows)}</strong> 部电视剧</span>
    <span class="stat"><strong>{released_count}</strong> 已发行</span>
    <span class="stat"><strong>{unreleased_count}</strong> 未发行</span>
    <span class="stat">更新于 <strong>{last_updated}</strong></span>
  </div>
</header>

<div class="toolbar">
  <input type="text" id="searchInput" placeholder="🔍 搜索片名、角色..." oninput="filterCards()">
  <select id="yearFilter" onchange="filterCards()">
    <option value="">全部年份</option>
    {year_options}
  </select>
  <select id="genreFilter" onchange="filterCards()">
    <option value="">全部类型</option>
    {genre_options}
  </select>
  <select id="typeFilter" onchange="filterCards()">
    <option value="">全部作品</option>
    <option value="movie">仅电影</option>
    <option value="tv">仅电视剧</option>
  </select>
  <select id="releasedFilter" onchange="filterCards()">
    <option value="">全部状态</option>
    <option value="released">已发行</option>
    <option value="unreleased">未发行</option>
  </select>
  <button class="btn" onclick="resetFilters()">重置</button>
</div>

<div class="section-header"><h2>🎬 电影作品</h2></div>
<div class="grid" id="movieGrid">
{movie_cards}
</div>

<div class="section-header"><h2>📺 电视剧作品</h2></div>
<div class="grid" id="tvGrid">
{tv_cards}
</div>

<!-- Global Detail Overlay -->
<div id="detailOverlay" class="detail-overlay" style="display:none;">
  <div class="detail-backdrop" id="detailBackdrop">
    <div class="detail-backdrop-overlay"></div>
  </div>
  <div class="detail-content">
    <button class="detail-close" id="detailCloseBtn" aria-label="关闭">×</button>
    <h2 id="detailTitle"></h2>
    <p class="detail-role" id="detailRole"></p>
    <div class="detail-tags" id="detailTags"></div>
    <p class="detail-overview" id="detailOverview"></p>
    <a href="#" target="_blank" class="tmdb-link" id="detailTmdbLink">在 TMDb 查看详情 →</a>
    <button class="close-detail-btn" id="detailCollapseBtn">收起 ↑</button>
  </div>
</div>

<footer class="footer">
  <p>数据来源：<a href="https://www.themoviedb.org" target="_blank" style="color:var(--accent)">The Movie Database (TMDb)</a></p>
  <p style="margin-top:8px;">© 2026 Favorite Movies · 仅供学习交流使用</p>
</footer>

<script>
const MOVIE_DATA = {detail_json};
const DETAIL_MAP = {{}};
MOVIE_DATA.forEach(m => {{ DETAIL_MAP[m.path] = m; }});

function el(id) {{ return document.getElementById(id); }}

function openDetail(path) {{
  const m = DETAIL_MAP[path];
  if (!m) return;
  const overlay = el('detailOverlay');
  const titleEl = el('detailTitle');
  const roleEl = el('detailRole');
  const tagsEl = el('detailTags');
  const overviewEl = el('detailOverview');
  const tmdbLinkEl = el('detailTmdbLink');
  const backdropEl = el('detailBackdrop');

  titleEl.textContent = m.title + ' ';
  const yearSpan = document.createElement('span');
  yearSpan.className = 'detail-year';
  yearSpan.textContent = '(' + m.year + ')';
  titleEl.appendChild(yearSpan);

  roleEl.innerHTML = '饰 <strong>' + m.role + '</strong>';
  tagsEl.innerHTML = '<span class="tag">' + m.type + '</span>' +
    m.genres.map(g => '<span class="tag genre-tag">' + g + '</span>').join('');
  overviewEl.textContent = m.overview;
  tmdbLinkEl.href = m.tmdbUrl;
  backdropEl.style.backgroundImage = 'url(' + m.backdrop + ')';

  overlay.style.display = 'block';
  document.body.style.overflow = 'hidden';
  overlay.scrollTop = 0;
}}

function closeDetail() {{
  const overlay = el('detailOverlay');
  if (overlay) overlay.style.display = 'none';
  document.body.style.overflow = '';
}}

document.addEventListener('click', function(e) {{
  if (e.target.closest('#detailCloseBtn') || e.target.closest('#detailCollapseBtn')) {{ closeDetail(); return; }}
  if (e.target.closest('.tmdb-link')) return;
  if (e.target.closest('.detail-overlay')) return;
  const card = e.target.closest('.card');
  if (card) {{ const path = card.dataset.path; if (path) openDetail(path); }}
}});

document.addEventListener('keydown', function(e) {{ if (e.key === 'Escape') closeDetail(); }});

function filterCards() {{
  const search = el('searchInput').value.toLowerCase();
  const year = el('yearFilter').value;
  const genre = el('genreFilter').value;
  const type = el('typeFilter').value;
  document.querySelectorAll('.card').forEach(card => {{
    const title = card.querySelector('.card-title')?.textContent.toLowerCase() || '';
    const role = card.querySelector('.card-role')?.textContent.toLowerCase() || '';
    let show = true;
    if (search && !title.includes(search) && !role.includes(search)) show = false;
    if (year && card.dataset.year !== year) show = false;
    if (genre && !(card.dataset.genres || '').includes(genre)) show = false;
    if (type && card.dataset.type !== type) show = false;
    card.classList.toggle('hidden', !show);
  }});
}}

function resetFilters() {{
  el('searchInput').value = '';
  el('yearFilter').value = '';
  el('genreFilter').value = '';
  el('typeFilter').value = '';
  filterCards();
}}
</script>

</body>
</html>'''
    return html


def update_index(base_dir, actor):
    """Add/update this actor in data/actors.json."""
    idx_path = os.path.join(base_dir, 'data', 'actors.json')
    if os.path.exists(idx_path):
        with open(idx_path) as f:
            idx = json.load(f)
    else:
        idx = {"actors": []}

    entry = {
        "slug": actor['slug'],
        "name": actor['person']['name'],
        "name_zh": actor['person'].get('name_zh', actor['person']['name']),
        "tmdb_id": actor['person'].get('tmdb_id'),
        "bio": actor['person'].get('bio', ''),
        "cover": actor['person'].get('profile') or (actor['movies'][0]['poster'] if actor['movies'] else ''),
        "profile": actor['person'].get('profile', ''),
        "movieCount": len(actor['movies']),
        "tvCount": len(actor['tvShows']),
        "lastUpdated": actor.get('lastUpdated', '')
    }

    # Replace existing or append
    replaced = False
    for i, a in enumerate(idx['actors']):
        if a['slug'] == actor['slug']:
            idx['actors'][i] = entry
            replaced = True
            break
    if not replaced:
        idx['actors'].append(entry)

    with open(idx_path, 'w') as f:
        json.dump(idx, f, ensure_ascii=False, indent=2)
    return idx


def main():
    if len(sys.argv) < 2:
        print("Usage: python generate_actor.py <data-file.json>")
        sys.exit(1)

    data_file = sys.argv[1]
    base_dir = os.path.dirname(os.path.abspath(data_file))
    # base_dir is .../repo/data ; repo root is parent
    repo_root = os.path.dirname(base_dir)

    with open(data_file) as f:
        actor = json.load(f)

    slug = actor['slug']
    html = build_page(actor)

    out_path = os.path.join(repo_root, 'actor', f'{slug}.html')
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w') as f:
        f.write(html)

    idx = update_index(repo_root, actor)

    print(f"✓ Generated actor/{slug}.html ({len(html):,} bytes)")
    print(f"✓ Updated data/actors.json ({len(idx['actors'])} actors total)")


if __name__ == '__main__':
    main()