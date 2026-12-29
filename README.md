# 喜爱的演员作品集 | Favorite Movies

一个收藏演员电影/电视剧作品的静态网站。每个演员对应一个独立页面。

## 网站结构

```
├── index.html              # 首页：演员索引（动态加载 data/actors.json）
├── generate_actor.py       # 演员页面生成器
├── data/
│   ├── actors.json         # 演员索引（首页读取）
│   └── anne-hathaway.json  # 单个演员数据
└── actor/
    └── anne-hathaway.html  # 单个演员的作品页（由生成器生成）
```

## 功能

- 🎭 首页演员索引：显示所有演员卡片，支持搜索
- 🎬 每个演员独立页面：电影 + 电视剧完整列表
- 🔍 搜索 / 📅 年份筛选 / 🎭 类型筛选 / 电影电视剧切换
- 🖼️ 海报 + 点击查看详情（剧照背景 + 剧情简介）
- 🌙 暗黑主题，📱 响应式布局

## 添加新演员

### 方式一：手动（推荐，完全可控）

1. **准备数据文件** `data/<演员名slug>.json`，格式参考 `data/anne-hathaway.json`：

```json
{
  "slug": "emma-stone",
  "person": {
    "name": "Emma Stone",
    "name_zh": "艾玛·斯通",
    "tmdb_id": 5062,
    "bio": "演员简介..."
  },
  "lastUpdated": "2026-12-29",
  "movies": [
    {
      "title_en": "La La Land",
      "year": 2016,
      "role": "Mia Dolan",
      "overview": "剧情简介...",
      "poster": "https://image.tmdb.org/...",
      "backdrop": "https://image.tmdb.org/...",
      "genres": ["Romance", "Drama"],
      "type": "movie",
      "tmdbPath": "/movie/313369-la-la-land"
    }
  ],
  "tvShows": []
}
```

2. **生成页面**：
```bash
python generate_actor.py data/emma-stone.json
```
这会生成 `actor/emma-stone.html` 并自动更新 `data/actors.json`。

3. **提交推送**：
```bash
git add . && git commit -m "Add actor emma-stone" && git push
```

### 方式二：让 AI 助手抓取

直接告诉 AI 助手演员名字（如"添加艾玛·斯通"），它会：
1. 从 TMDb 抓取该演员全部作品数据
2. 生成 `data/<slug>.json`
3. 运行生成器创建页面
4. 提交推送

## 数据来源

[TMDb](https://www.themoviedb.org)（The Movie Database），海报/剧照使用 TMDb CDN 外链。

## 本地预览

由于首页用 fetch 加载 JSON，需起本地服务器：
```bash
python3 -m http.server 8000
# 浏览器打开 http://localhost:8000
```

## 部署

纯静态网站，部署到 GitHub Pages / Vercel / Netlify / Cloudflare Pages 均可。
