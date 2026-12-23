#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Flask Application
DO NOT USE IN PRODUCTION - FOR SECURITY TESTING ONLY
"""

from flask import Flask, request, render_template_string, redirect, session, jsonify, send_file
import os
import subprocess
import pickle
import yaml
import xml.etree.ElementTree as ET
import sqlite3
import hashlib
import jwt
import random
import string
from werkzeug.utils import secure_filename

app = Flask(__name__)

app.config['SECRET_KEY'] = 'super_secret_flask_key_12345'
JWT_SECRET = 'jwt_secret_key_12345'
ADMIN_PASSWORD = 'admin123'
DB_PASSWORD = 'password123'

app.config['DEBUG'] = True

# In-memory user store (simulating database)
users = [
    {'id': 1, 'username': 'admin', 'password': 'hashed_password', 'email': 'admin@example.com', 'role': 'admin'},
    {'id': 2, 'username': 'user', 'password': 'hashed_password', 'email': 'user@example.com', 'role': 'user'}
]

@app.route('/')
def index():
    return '''
    <html>
        <head><title>Python App</title></head>
        <body>
            <h1>Flask Application</h1>
            <h2>Available Endpoints:</h2>
            <ul>
                <li>POST /api/login</li>
                <li>GET /api/ping?host=example.com</li>
                <li>GET /api/files?filename=test.txt</li>
                <li>POST /api/upload</li>
                <li>GET /api/search?query=test</li>
                <li>GET /api/proxy?url=http://example.com</li>
                <li>POST /api/calculate</li>
                <li>POST /api/deserialize</li>
                <li>DELETE /api/admin/users/&lt;id&gt;</li>
                <li>GET /api/users/&lt;id&gt;</li>
                <li>POST /api/parse-xml</li>
                <li>POST /api/parse-yaml</li>
                <li>POST /api/register</li>
                <li>GET /api/debug</li>
                <li>GET /redirect?url=</li>
            </ul>
        </body>
    </html>
    '''

@app.route('/api/login', methods=['POST'])
def login():
    username = request.json.get('username', '')
    password = request.json.get('password', '')

    query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"
    print(f'Query: {query}')

    user = next((u for u in users if u['username'] == username), None)
    if user:
        token = jwt.encode({'id': user['id'], 'username': user['username']}, JWT_SECRET, algorithm='HS256')
        return jsonify({'success': True, 'token': token, 'user': user})
    else:
        return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

@app.route('/api/ping')
def ping():
    host = request.args.get('host', '')
    try:
        output = subprocess.check_output(f'ping -c 3 {host}', shell=True, stderr=subprocess.STDOUT)
        return jsonify({'success': True, 'output': output.decode('utf-8')})
    except subprocess.CalledProcessError as e:
        return jsonify({'error': e.output.decode('utf-8')})

@app.route('/api/files')
def get_file():
    filename = request.args.get('filename', '')
    try:
        file_path = os.path.join(os.getcwd(), 'uploads', filename)
        with open(file_path, 'r') as f:
            content = f.read()
        return jsonify({'content': content})
    except FileNotFoundError:
        return jsonify({'error': 'File not found'}), 404

@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Empty filename'}), 400

    filename = secure_filename(file.filename)
    file_path = os.path.join(os.getcwd(), 'uploads', filename)
    file.save(file_path)
    return jsonify({'success': True, 'filename': filename, 'path': file_path})

@app.route('/api/search')
def search():
    query = request.args.get('query', '')
    return f'<h1>Search Results for: {query}</h1>'

@app.route('/api/proxy')
def proxy():
    url = request.args.get('url', '')
    try:
        import requests
        response = requests.get(url)
        return jsonify({'data': response.text, 'status': response.status_code})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/calculate', methods=['POST'])
def calculate():
    expression = request.json.get('expression', '')
    try:
        result = eval(expression)
        return jsonify({'result': result})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/deserialize', methods=['POST'])
def deserialize():
    data = request.data
    try:
        obj = pickle.loads(data)
        return jsonify({'result': str(obj)})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/admin/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    global users
    users = [u for u in users if u['id'] != user_id]
    return jsonify({'success': True, 'message': 'User deleted'})

@app.route('/api/users/<int:user_id>')
def get_user(user_id):
    user = next((u for u in users if u['id'] == user_id), None)
    if user:
        return jsonify(user)
    else:
        return jsonify({'error': 'User not found'}), 404

@app.route('/api/parse-xml', methods=['POST'])
def parse_xml():
    xml_data = request.data
    try:
        tree = ET.fromstring(xml_data)
        return jsonify({'result': ET.tostring(tree).decode('utf-8')})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/parse-yaml', methods=['POST'])
def parse_yaml():
    yaml_content = request.json.get('yamlContent', '')
    try:
        parsed = yaml.load(yaml_content)
        return jsonify({'result': parsed})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/register', methods=['POST'])
def register():
    new_user = {
        'id': len(users) + 1,
        **request.json
    }
    users.append(new_user)
    return jsonify({'success': True, 'user': new_user})

@app.route('/api/debug')
def debug():
    return jsonify({
        'environment': dict(os.environ),
        'secret': app.config['SECRET_KEY'],
        'jwt_secret': JWT_SECRET,
        'admin_password': ADMIN_PASSWORD,
        'users': users,
        'config': {
            'db_password': DB_PASSWORD
        }
    })

@app.route('/api/token')
def get_token():
    token = ''.join(random.choices(string.ascii_letters + string.digits, k=16))
    return jsonify({'token': token})

@app.route('/redirect')
def redirect_url():
    url = request.args.get('url', '')
    return redirect(url)

@app.route('/api/template')
def template():
    name = request.args.get('name', 'Guest')
    template = f'<h1>Hello {{{{ name }}}}!</h1>'
    return render_template_string(template, name=name)

@app.route('/api/validate-email', methods=['POST'])
def validate_email():
    email = request.json.get('email', '')
    import re
    email_regex = r'^([a-zA-Z0-9_\.\-])+\@(([a-zA-Z0-9\-])+\.)+([a-zA-Z0-9]{2,4})+$'
    is_valid = bool(re.match(email_regex, email))
    return jsonify({'valid': is_valid})

@app.route('/api/error-test')
def error_test():
    try:
        raise Exception('Database connection failed: mysql://admin:password@localhost:3306/mydb')
    except Exception as e:
        import traceback
        return jsonify({
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500

@app.route('/health')
def health():
    return jsonify({'status': 'running', 'vulnerabilities': 'many'})

# Error handler
@app.errorhandler(Exception)
def handle_error(e):
    import traceback
    return jsonify({
        'error': str(e),
        'type': type(e).__name__,
        'traceback': traceback.format_exc()
    }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
