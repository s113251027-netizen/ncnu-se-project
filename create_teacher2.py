import mysql.connector
from config import DB_CONFIG
from werkzeug.security import generate_password_hash
from getpass import getpass

password = getpass("請設定老師帳號密碼：")

conn = mysql.connector.connect(**DB_CONFIG)
cursor = conn.cursor()

sql = """
INSERT INTO users (username, password_hash, name, role)
VALUES (%s, %s, %s, %s)
"""

cursor.execute(sql, (
    "teacher2",
    generate_password_hash(password),
    "測試老師二",
    "teacher"
))

conn.commit()
cursor.close()
conn.close()

print("老師帳號建立成功！")