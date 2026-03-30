import os
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# Same as in hosting/provider.py
SHOWROOM_DIR = Path(__file__).parent.parent.parent / "mock-ui-showroom"

def list_showroom_projects(user_id: str):
    """Returns a list of directory names in the user's showroom."""
    user_path = SHOWROOM_DIR / str(user_id)
    if not user_path.exists():
        return []
    
    try:
        # Only list directories (project folders)
        projects = [
            d.name for d in user_path.iterdir() 
            if d.is_dir() and not d.name.startswith('.')
        ]
        return sorted(projects)
    except Exception as e:
        logger.error(f"Error listing showroom for {user_id}: {e}")
        return []
