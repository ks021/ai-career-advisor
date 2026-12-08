# 从环境变量读取配置,Key 不写死在代码里
import os
from dotenv import load_dotenv

load_dotenv()  # 加载项目根目录的 .env 文件


class Settings:
    # 数据库连接串,默认本地 SQLite
    DB_URL = os.getenv("DB_URL", "sqlite:///./career.db")

    # 大模型配置(OpenAI 兼容协议接 DeepSeek)
    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    # 测试数据文件
    DATA_FILE = os.getenv("DATA_FILE", "./测试数据.xlsx")


# 全局唯一配置对象,其他文件 from app.config import settings
settings = Settings()
