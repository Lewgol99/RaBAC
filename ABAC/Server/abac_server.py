from flask import Flask, request, jsonify
import threading

app = Flask(__name__)
raft = None 

@app.route("/")
def server_status():
    return {
        "service": 'Attribute Server',
        "status": 'Connected'
    }

@app.route('/get_attributes/<category>/<entity>')
def get_attributes(category, entity):
    attrs = raft.attributes.get(category, {}).get(entity)
    if attrs is not None:
        print(f'[get_attributes] served {category}/{entity} to {request.remote_addr}', flush=True)
        return jsonify({'attributes': attrs}), 200
    print(f'[get_attributes] 404 for {category}/{entity} (requested by {request.remote_addr})', flush=True)
    return jsonify({'error': 'Not found'}), 404

def start_attribute_server(raft_node, port=5000):
    global raft
    raft = raft_node
    threading.Thread(target=lambda: app.run(host='0.0.0.0', port=port, threaded=True),
                     daemon=True).start()
