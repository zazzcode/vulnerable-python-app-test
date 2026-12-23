# Python Application

**⚠️ WARNING: This application should NEVER be deployed to production!**

This is a Flask application.

## Features

- Flask framework with Python
- User authentication
- File upload/download
- Database operations (simulated)
- External API integration
- Search functionality
- Admin operations
- Multiple data parsers (XML, YAML, JSON)

## Python 3.13 Compatibility Note

This application targets Python 3.13 compatibility. Many older packages from 2017-2019 cannot be used due to:
- Lack of pre-built wheels for Python 3.13
- Use of deprecated Python modules (like `pipes`)
- Build system incompatibilities

## Setup

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\\Scripts\\activate

# Install dependencies
pip install -r requirements.lock.txt

# Run the application
python app.py

# Application will run on http://localhost:5000
```

## Dependencies

`requirements.txt` and `requirements-dev.txt` name the packages that this project chooses.
The two `.lock.txt` files are generated from them and name every package that is
installed. To change a package, edit the first file and generate the second one again, as its
first lines say.

## Tests

```bash
pip install -r requirements-dev.lock.txt
python -m pytest
```

The tests use only invented data and local stand-ins. They need no network.

## Security Testing

```bash
# Run Snyk test
snyk test --file=requirements.lock.txt --package-manager=pip --command=python3

# View dependency tree
pip list

# Generate requirements with versions
pip freeze > installed-requirements.txt
```

## API Endpoints

- `POST /api/login`
- `GET /api/ping?host=example.com`
- `GET /api/files?filename=test.txt`
- `POST /api/upload`
- `GET /api/search?query=test`
- `GET /api/proxy?url=http://example.com`
- `POST /api/calculate`
- `POST /api/deserialize`
- `DELETE /api/admin/users/1`
- `GET /api/users/1`
- `POST /api/parse-xml`
- `POST /api/parse-yaml`
- `POST /api/register`
- `GET /api/debug`
- `GET /redirect?url=`
- `GET /api/token`

## License

MIT License - Use for educational and testing purposes only.

## Disclaimer

**DO NOT use this application in production environments. It should only be used in isolated, controlled environments for security testing and education.**
