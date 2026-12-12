import mysql.connector
from config import DB_CONFIG
from werkzeug.security import generate_password_hash

conn = mysql.connector.connect(**DB_CONFIG)
cursor = conn.cursor()

users = [
    ("student", generate_password_hash("Student123!"), "測試學生", "student"),
    ("admin", generate_password_hash("Admin123!"), "系統管理員", "admin")
]

sql = """
INSERT INTO users (username, password_hash, name, role)
VALUES (%s, %s, %s, %s)
"""

cursor.executemany(sql, users)
conn.commit()

cursor.close()
conn.close()

print("測試帳號建立成功！")