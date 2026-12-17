import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

def configure_logging(config,base_dir):
    path=Path(config.get('logging','directory'))
    if not path.is_absolute(): path=Path(base_dir)/path
    path.mkdir(parents=True,exist_ok=True)
    handler=RotatingFileHandler(path/'td_simulator.log',maxBytes=config.get('logging','max_file_size_mb')*1024*1024,backupCount=config.get('logging','backup_count'),encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s UTC | %(levelname)s | %(name)s | %(message)s'))
    root=logging.getLogger(); root.handlers.clear(); root.addHandler(handler); root.setLevel(config.get('application','log_level'))
    return path/'td_simulator.log'
