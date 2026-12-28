# 安妮·海瑟薇作品集 | Anne Hathaway Filmography

一个展示安妮·海瑟薇（Anne Hathaway）全部电影和电视剧作品的网页。

## 功能

- 🎬 完整作品列表（46 部电影 + 4 部电视剧）
- 🔍 按片名、角色搜索
- 📅 按年份筛选
- 🎭 按类型筛选
- 🖼️ 海报展示 & 悬停预览
- 📖 点击查看剧情简介、剧照
- 🌙 暗黑主题
- 📱 响应式布局（适配手机/平板/桌面）

## 数据来源

所有数据来自 [The Movie Database (TMDb)](https://www.themoviedb.org)。

## 部署

本项目是纯静态网站，可直接部署到：
- GitHub Pages
- Vercel
- Netlify
- Cloudflare Pages

### GitHub Pages 部署步骤

1. Fork 或创建本仓库
2. 进入 Settings → Pages
3. Source 选择 `main` 分支，目录 `/` (root)
4. 保存，等待几秒即可访问 `https://<username>.github.io/anne-hathaway-movies/`

## 本地预览

```bash
# 直接用浏览器打开
open index.html
```

## 更新数据

如需获取最新影片数据，可重新运行数据抓取脚本（需自行配置）。

## 技术栈

- 纯 HTML/CSS/JS（无框架依赖）
- 数据存储在 `movies.json`
- 图片使用 TMDb CDN 外链

## License

仅供学习交流使用。
