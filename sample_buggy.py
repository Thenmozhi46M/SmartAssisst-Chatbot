import sqlite3

def get_user(username):
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    # Bug 1: SQL Injection vulnerability
    query = f"SELECT * FROM users WHERE username = '{username}'"
    cursor.execute(query)
    return cursor.fetchone()

def calculate_average(numbers):
    # Bug 2: ZeroDivisionError on empty list
    total = sum(numbers)
    return total / len(numbers)