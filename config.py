"""
Configuration settings for DATEV Document Upload Service
"""

import os
from typing import List

class Config:
    """Base configuration class"""
    
    # DATEV API URLs
    DATEV_SANDBOX_BASE_URL = os.getenv(
        "DATEV_SANDBOX_BASE_URL", 
        "https://api-name.api.datev.de/platform-sandbox"
    )
    DATEV_PRODUCTION_BASE_URL = os.getenv(
        "DATEV_PRODUCTION_BASE_URL", 
        "https://api-name.api.datev.de/platform"
    )
    
    # Application settings
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"
    SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
    
    # File upload settings
    MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", 20 * 1024 * 1024))  # 20MB
    UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")
    
    # CORS settings
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8080",
        "http://127.0.0.1:8080"
    ]
    
    # Database settings (for production)
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./datev.db")
    
    # Logging settings
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = os.getenv("LOG_FILE", "datev.log")
    
    # Supported file types
    SUPPORTED_FILE_TYPES = {
        'image/*': ['.jpeg', '.jpg', '.png', '.gif', '.bmp'],
        'application/pdf': ['.pdf'],
        'application/msword': ['.doc'],
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx']
    }
    
    # Image optimization settings
    IMAGE_QUALITY = 85
    IMAGE_OPTIMIZE = True

class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    LOG_LEVEL = "DEBUG"

class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    LOG_LEVEL = "WARNING"

class TestingConfig(Config):
    """Testing configuration"""
    DEBUG = True
    TESTING = True
    DATABASE_URL = "sqlite:///./test.db"

# Configuration mapping
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}

def get_config(config_name: str = None) -> Config:
    """Get configuration based on environment"""
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'default')
    
    return config.get(config_name, config['default'])

def setup_logging(logger_name: str = "datev", log_file: str = None, log_level: str = None):
    """Set up global logging with color and datetime, for use across the project."""
    import logging
    try:
        from colorlog import ColoredFormatter
        colorlog_available = True
    except ImportError:
        colorlog_available = False

    log_file = log_file or Config.LOG_FILE
    log_level = log_level or Config.LOG_LEVEL
    log_level = getattr(logging, log_level.upper(), logging.INFO)

    logger = logging.getLogger(logger_name)
    logger.setLevel(log_level)
    logger.handlers.clear()

    # Console handler with color
    stream_handler = logging.StreamHandler()
    if colorlog_available:
        formatter = ColoredFormatter(
            "%(log_color)s%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
            log_colors={
                'DEBUG':    'cyan',
                'INFO':     'green',
                'WARNING':  'yellow',
                'ERROR':    'red',
                'CRITICAL': 'bold_red',
            }
        )
    else:
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    # File handler (no color)
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    logger.propagate = False
    return logger 