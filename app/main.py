# FastAPI 启动入口
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.routers.api import router

# 静态目录绝对路径,避免受启动目录影响
STATIC_DIR = Path(__file__).resolve().parent / "static"

# 关闭默认文档页(默认从国外 CDN 加载脚本),改用本地静态资源
app = FastAPI(title="AI 职业规划辅助系统", docs_url=None, redoc_url=None)

# 允许前端跨域(演示用)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载本地静态目录:浏览器通过 /static/... 访问 app/static 下的文件
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

app.include_router(router)


@app.get("/docs", include_in_schema=False)
def custom_docs():
    return HTMLResponse("""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="/static/swagger/swagger-ui.css">
<title>AI 职业规划辅助系统 - Swagger UI</title>
</head>
<body>
<div id="swagger-ui"></div>
<script src="/static/swagger/swagger-ui-bundle.js"></script>
<script src="/static/swagger/swagger-ui-standalone-preset.js"></script>
<script>
const ui = SwaggerUIBundle({
  url: '/openapi.json',
  dom_id: '#swagger-ui',
  layout: 'BaseLayout',
  deepLinking: true,
  presets: [SwaggerUIBundle.presets.apis, SwaggerUIStandalonePreset]
})
</script>
</body>
</html>
""")


@app.get("/")
def root():
    return {"service": "AI 职业规划辅助系统", "docs": "/docs"}
