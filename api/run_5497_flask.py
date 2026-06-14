import sys, traceback, json
from app import create_app
app = create_app()

# Override error handler with verbose logging
@app.errorhandler(Exception)
def handle_exception(e):
    sys.stderr.write('=== EXCEPTION CAUGHT ===\n')
    traceback.print_exc(file=sys.stderr)
    sys.stderr.write('=== END ===\n')
    sys.stderr.flush()
    from flask import jsonify
    try:
        return jsonify({"error": f"{type(e).__name__}: {str(e)}"}), 500
    except Exception as inner:
        sys.stderr.write(f'JSONIFY FAILED: {inner}\n')
        sys.stderr.flush()
        return f"error: {e}", 500, {'Content-Type': 'text/plain'}

# Log all requests
@app.before_request
def log_request():
    sys.stderr.write(f'>>> REQUEST: {request.method} {request.path}\n')
    sys.stderr.flush()

from flask import request

if __name__ == '__main__':
    import os
    port = int(os.environ.get('FLASK_PORT', 5497))
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False, threaded=True)
