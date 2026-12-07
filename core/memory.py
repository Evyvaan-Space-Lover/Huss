import os
import re
import sqlite3

from core.storage import get_database_path

DATA_DIR = get_database_path().parent
DB_PATH = get_database_path()
