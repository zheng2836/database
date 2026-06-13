import sqlite3
import json
from datetime import datetime

DB_PATH = "data.db"

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """初始化系统表，用于存储用户创建的表格元数据"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # 创建系统表：存储所有用户自定义表的信息
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS _system_tables (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            table_name TEXT UNIQUE NOT NULL,
            created_at TEXT NOT NULL,
            description TEXT
        )
    ''')
    
    # 创建系统表：存储所有表的字段定义
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS _system_columns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            table_name TEXT NOT NULL,
            column_name TEXT NOT NULL,
            column_type TEXT NOT NULL DEFAULT 'TEXT',
            is_nullable INTEGER DEFAULT 1,
            is_primary_key INTEGER DEFAULT 0,
            UNIQUE(table_name, column_name)
        )
    ''')
    
    conn.commit()
    conn.close()

def create_table(table_name: str, columns: list, description: str = ""):
    """
    创建新表
    columns: [{"name": "col1", "type": "TEXT", "nullable": true, "primary_key": false}, ...]
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        # 检查表名是否已存在
        cursor.execute("SELECT 1 FROM _system_tables WHERE table_name = ?", (table_name,))
        if cursor.fetchone():
            return {"success": False, "error": f"表 '{table_name}' 已存在"}
        
        # 验证列定义
        if not columns:
            return {"success": False, "error": "至少需要定义一个列"}
        
        # 构建CREATE TABLE语句
        column_defs = []
        for col in columns:
            col_def = f"{col['name']} {col['type']}"
            if col.get('primary_key'):
                col_def += " PRIMARY KEY"
            if not col.get('nullable', True):
                col_def += " NOT NULL"
            column_defs.append(col_def)
        
        create_sql = f"CREATE TABLE \"{table_name}\" ({', '.join(column_defs)})"
        cursor.execute(create_sql)
        
        # 记录表元数据
        cursor.execute(
            "INSERT INTO _system_tables (table_name, created_at, description) VALUES (?, ?, ?)",
            (table_name, datetime.now().isoformat(), description)
        )
        
        # 记录列元数据
        for col in columns:
            cursor.execute(
                "INSERT INTO _system_columns (table_name, column_name, column_type, is_nullable, is_primary_key) VALUES (?, ?, ?, ?, ?)",
                (table_name, col['name'], col['type'], 1 if col.get('nullable', True) else 0, 1 if col.get('primary_key') else 0)
            )
        
        conn.commit()
        return {"success": True, "message": f"表 '{table_name}' 创建成功"}
    
    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def drop_table(table_name: str):
    """删除表"""
    if table_name.startswith('_'):
        return {"success": False, "error": "不能删除系统表"}
    
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute(f"DROP TABLE IF EXISTS \"{table_name}\"")
        cursor.execute("DELETE FROM _system_tables WHERE table_name = ?", (table_name,))
        cursor.execute("DELETE FROM _system_columns WHERE table_name = ?", (table_name,))
        conn.commit()
        return {"success": True, "message": f"表 '{table_name}' 已删除"}
    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def add_column(table_name: str, column_name: str, column_type: str = "TEXT", nullable: bool = True):
    """添加列"""
    if table_name.startswith('_'):
        return {"success": False, "error": "不能修改系统表"}
    
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        # 检查列是否已存在
        cursor.execute("SELECT 1 FROM _system_columns WHERE table_name = ? AND column_name = ?", (table_name, column_name))
        if cursor.fetchone():
            return {"success": False, "error": f"列 '{column_name}' 已存在"}
        
        alter_sql = f"ALTER TABLE \"{table_name}\" ADD COLUMN \"{column_name}\" {column_type}"
        if not nullable:
            alter_sql += " NOT NULL DEFAULT NULL"
        
        cursor.execute(alter_sql)
        cursor.execute(
            "INSERT INTO _system_columns (table_name, column_name, column_type, is_nullable, is_primary_key) VALUES (?, ?, ?, ?, ?)",
            (table_name, column_name, column_type, 1 if nullable else 0, 0)
        )
        conn.commit()
        return {"success": True, "message": f"列 '{column_name}' 添加成功"}
    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def drop_column(table_name: str, column_name: str):
    """删除列（SQLite不支持直接删除列，需要重建表）"""
    if table_name.startswith('_'):
        return {"success": False, "error": "不能修改系统表"}
    
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        # 获取所有列
        cursor.execute("SELECT column_name FROM _system_columns WHERE table_name = ? ORDER BY id", (table_name,))
        columns = [row[0] for row in cursor.fetchall()]
        
        if column_name not in columns:
            return {"success": False, "error": f"列 '{column_name}' 不存在"}
        
        columns.remove(column_name)
        
        if not columns:
            return {"success": False, "error": "不能删除所有列"}
        
        # 获取列类型
        cursor.execute("SELECT column_name, column_type FROM _system_columns WHERE table_name = ?", (table_name,))
        col_types = {row[0]: row[1] for row in cursor.fetchall()}
        
        # 重建表
        temp_table = f"_temp_{table_name}"
        column_defs = [f"\"{col}\" {col_types[col]}" for col in columns]
        create_sql = f"CREATE TABLE \"{temp_table}\" ({', '.join(column_defs)})"
        cursor.execute(create_sql)
        
        # 复制数据
        select_cols = ', '.join([f"\"{col}\"" for col in columns])
        cursor.execute(f"INSERT INTO \"{temp_table}\" ({select_cols}) SELECT {select_cols} FROM \"{table_name}\"")
        
        # 删除旧表，重命名新表
        cursor.execute(f"DROP TABLE \"{table_name}\"")
        cursor.execute(f"ALTER TABLE \"{temp_table}\" RENAME TO \"{table_name}\"")
        
        # 更新元数据
        cursor.execute("DELETE FROM _system_columns WHERE table_name = ? AND column_name = ?", (table_name, column_name))
        conn.commit()
        return {"success": True, "message": f"列 '{column_name}' 已删除"}
    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def insert_row(table_name: str, data: dict):
    """插入一行数据"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        columns = list(data.keys())
        values = list(data.values())
        placeholders = ', '.join(['?' for _ in values])
        col_names = ', '.join([f"\"{col}\"" for col in columns])
        
        sql = f"INSERT INTO \"{table_name}\" ({col_names}) VALUES ({placeholders})"
        cursor.execute(sql, values)
        conn.commit()
        return {"success": True, "id": cursor.lastrowid, "message": "数据插入成功"}
    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def update_row(table_name: str, row_id: int, data: dict):
    """更新一行数据"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        set_clause = ', '.join([f"\"{key}\" = ?" for key in data.keys()])
        values = list(data.values()) + [row_id]
        
        sql = f"UPDATE \"{table_name}\" SET {set_clause} WHERE rowid = ?"
        cursor.execute(sql, values)
        conn.commit()
        
        if cursor.rowcount == 0:
            return {"success": False, "error": "未找到该行数据"}
        return {"success": True, "message": "数据更新成功"}
    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def delete_row(table_name: str, row_id: int):
    """删除一行数据"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute(f"DELETE FROM \"{table_name}\" WHERE rowid = ?", (row_id,))
        conn.commit()
        
        if cursor.rowcount == 0:
            return {"success": False, "error": "未找到该行数据"}
        return {"success": True, "message": "数据删除成功"}
    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def get_rows(table_name: str, page: int = 1, page_size: int = 10, filters: dict = None):
    """分页查询数据"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        offset = (page - 1) * page_size
        
        # 构建WHERE子句
        where_clause = ""
        params = []
        if filters:
            conditions = []
            for key, value in filters.items():
                conditions.append(f"\"{key}\" = ?")
                params.append(value)
            if conditions:
                where_clause = " WHERE " + " AND ".join(conditions)
        
        # 查询总数
        count_sql = f"SELECT COUNT(*) FROM \"{table_name}\"{where_clause}"
        cursor.execute(count_sql, params)
        total = cursor.fetchone()[0]
        
        # 查询数据
        select_sql = f"SELECT * FROM \"{table_name}\"{where_clause} LIMIT ? OFFSET ?"
        cursor.execute(select_sql, params + [page_size, offset])
        rows = [dict(row) for row in cursor.fetchall()]
        
        return {
            "success": True,
            "data": rows,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size
            }
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def get_table_info(table_name: str):
    """获取表结构信息"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT * FROM _system_tables WHERE table_name = ?", (table_name,))
        table_meta = cursor.fetchone()
        
        if not table_meta:
            return {"success": False, "error": "表不存在"}
        
        cursor.execute("SELECT * FROM _system_columns WHERE table_name = ? ORDER BY id", (table_name,))
        columns = [dict(row) for row in cursor.fetchall()]
        
        return {
            "success": True,
            "table": dict(table_meta),
            "columns": columns
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def list_tables():
    """列出所有用户表"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT * FROM _system_tables ORDER BY created_at DESC")
        tables = [dict(row) for row in cursor.fetchall()]
        return {"success": True, "tables": tables}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()
