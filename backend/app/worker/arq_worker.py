from app.worker.jobs import parse_resume, redis_settings


class WorkerSettings:
    functions = [parse_resume]
    redis_settings = redis_settings()
