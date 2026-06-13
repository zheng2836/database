from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
import sys
sys.path.insert(0, '/workspace/src')
from database import (
    init_db, create_table, drop_table, add_column, drop_column,
    insert_row, update_row, delete_row, get_rows, get_table_info, list_tables
)

app = Flask(__name__)
CORS(app)

# 初始化数据库
init_db()

# ==================== API 路由 ====================

@app.route('/api/tables', methods=['GET'])
def api_list_tables():
    """获取所有表"""
    return jsonify(list_tables())

@app.route('/api/tables', methods=['POST'])
def api_create_table():
    """创建新表"""
    data = request.json
    table_name = data.get('table_name')
    columns = data.get('columns', [])
    description = data.get('description', '')
    
    if not table_name:
        return jsonify({"success": False, "error": "表名不能为空"}), 400
    
    result = create_table(table_name, columns, description)
    status_code = 200 if result['success'] else 400
    return jsonify(result), status_code

@app.route('/api/tables/<table_name>', methods=['GET'])
def api_get_table_info(table_name):
    """获取表结构信息"""
    return jsonify(get_table_info(table_name))

@app.route('/api/tables/<table_name>', methods=['DELETE'])
def api_drop_table(table_name):
    """删除表"""
    result = drop_table(table_name)
    status_code = 200 if result['success'] else 400
    return jsonify(result), status_code

@app.route('/api/tables/<table_name>/columns', methods=['POST'])
def api_add_column(table_name):
    """添加列"""
    data = request.json
    column_name = data.get('column_name')
    column_type = data.get('column_type', 'TEXT')
    nullable = data.get('nullable', True)
    
    if not column_name:
        return jsonify({"success": False, "error": "列名不能为空"}), 400
    
    result = add_column(table_name, column_name, column_type, nullable)
    status_code = 200 if result['success'] else 400
    return jsonify(result), status_code

@app.route('/api/tables/<table_name>/columns/<column_name>', methods=['DELETE'])
def api_drop_column(table_name, column_name):
    """删除列"""
    result = drop_column(table_name, column_name)
    status_code = 200 if result['success'] else 400
    return jsonify(result), status_code

@app.route('/api/tables/<table_name>/rows', methods=['GET'])
def api_get_rows(table_name):
    """分页查询数据"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 10, type=int)
    
    # 获取过滤条件
    filters = {}
    for key, value in request.args.items():
        if key not in ['page', 'page_size']:
            filters[key] = value
    
    result = get_rows(table_name, page, page_size, filters if filters else None)
    status_code = 200 if result['success'] else 400
    return jsonify(result), status_code

@app.route('/api/tables/<table_name>/rows', methods=['POST'])
def api_insert_row(table_name):
    """插入一行数据"""
    data = request.json
    if not data:
        return jsonify({"success": False, "error": "数据不能为空"}), 400
    
    result = insert_row(table_name, data)
    status_code = 200 if result['success'] else 400
    return jsonify(result), status_code

@app.route('/api/tables/<table_name>/rows/<int:row_id>', methods=['PUT'])
def api_update_row(table_name, row_id):
    """更新一行数据"""
    data = request.json
    if not data:
        return jsonify({"success": False, "error": "数据不能为空"}), 400
    
    result = update_row(table_name, row_id, data)
    status_code = 200 if result['success'] else 400
    return jsonify(result), status_code

@app.route('/api/tables/<table_name>/rows/<int:row_id>', methods=['DELETE'])
def api_delete_row(table_name, row_id):
    """删除一行数据"""
    result = delete_row(table_name, row_id)
    status_code = 200 if result['success'] else 400
    return jsonify(result), status_code

# ==================== 前端页面路由 ====================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory('static', filename)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
