from app.database.mongodb import MongoStore
from app.core.config import get_settings

settings = get_settings()
store = MongoStore(settings.mongodb_uri, settings.mongodb_database)
