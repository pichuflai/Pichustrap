from pathlib import Path
from ..core import list_backups, create_backup, restore_backup, backup_dir

def describe_backups(config_path=None):
    items = list_backups(config_path) if config_path else list_backups()
    return [{"path":str(p),"name":p.name,"size":p.stat().st_size,
             "modified":p.stat().st_mtime} for p in items if p.is_file()]

def restore_selected(source, config_path=None):
    return restore_backup(source, config_path) if config_path else restore_backup(source)
