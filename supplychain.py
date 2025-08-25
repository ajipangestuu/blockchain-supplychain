import hashlib, json
from time import time
from flask import Flask, request, jsonify


class Block:
    def __init__(self, index, timestamp, events, prior_hash, nonce=0):
        self.index = index
        self.timestamp = timestamp
        self.events = events
        self.prior_hash = prior_hash
        self.nonce = nonce
        self.hash = self.calculate_hash()

    def calculate_hash(self):
        block_string = json.dumps({
            "index": self.index,
            "timestamp": self.timestamp,
            "events": self.events,
            "prior_hash": self.prior_hash,
            "nonce": self.nonce
        }, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    def to_dict(self):
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "events": self.events,
            "prior_hash": self.prior_hash,
            "nonce": self.nonce,
            "hash": self.hash
        }


class SupplyChainBlockchain:
    def __init__(self, difficulty=3):
        self.chain = []
        self.pending_events = []
        self.difficulty = difficulty
        self.create_genesis_block()

    def create_genesis_block(self):
        genesis = Block(0, time(), ["Genesis Block"], "0")
        self.chain.append(genesis)

    def get_last_block(self):
        return self.chain[-1]

    def add_event(self, event):
        self.pending_events.append(event)

    def proof_of_work(self, block):
        while not block.hash.startswith("0" * self.difficulty):
            block.nonce += 1
            block.hash = block.calculate_hash()
        return block

    def mine_pending_events(self):
        if not self.pending_events:
            return None
        new_block = Block(
            index=len(self.chain),
            timestamp=time(),
            events=self.pending_events,
            prior_hash=self.get_last_block().hash
        )
        mined_block = self.proof_of_work(new_block)
        self.chain.append(mined_block)
        self.pending_events = []
        return mined_block

    # Supply chain specific events
    def register_product(self, product_id, owner, location=None, notes=None):
        event = {
            "type": "REGISTER",
            "product_id": product_id,
            "owner": owner,
            "location": location,
            "notes": notes
        }
        self.add_event(event)

    def transfer_product(self, product_id, from_party, to_party, location=None, notes=None):
        event = {
            "type": "TRANSFER",
            "product_id": product_id,
            "from": from_party,
            "to": to_party,
            "location": location,
            "notes": notes
        }
        self.add_event(event)

    def update_location(self, product_id, location, notes=None):
        event = {
            "type": "UPDATE_LOCATION",
            "product_id": product_id,
            "location": location,
            "notes": notes
        }
        self.add_event(event)

    # replay product state
    def replay_state(self):
        state = {}
        for block in self.chain:
            for event in (block.events if isinstance(block.events, list) else []):
                if isinstance(event, dict) and "product_id" in event:
                    pid = event["product_id"]
                    if pid not in state:
                        state[pid] = {}
                    if event["type"] == "REGISTER":
                        state[pid] = {
                            "owner": event["owner"],
                            "location": event.get("location"),
                            "notes": event.get("notes")
                        }
                    elif event["type"] == "TRANSFER":
                        state[pid]["owner"] = event["to"]
                        state[pid]["location"] = event.get("location")
                        state[pid]["notes"] = event.get("notes")
                    elif event["type"] == "UPDATE_LOCATION":
                        state[pid]["location"] = event["location"]
                        state[pid]["notes"] = event.get("notes")
        return state


# -------------------------
# Flask API
# -------------------------
app = Flask(__name__)
blockchain = SupplyChainBlockchain(difficulty=3)


@app.route("/register", methods=["POST"])
def register():
    data = request.json
    blockchain.register_product(
        product_id=data["product_id"],
        owner=data["owner"],
        location=data.get("location"),
        notes=data.get("notes")
    )
    return jsonify({"msg": f"Product {data['product_id']} registered (pending mining)"}), 201


@app.route("/transfer", methods=["POST"])
def transfer():
    data = request.json
    blockchain.transfer_product(
        product_id=data["product_id"],
        from_party=data["from"],
        to_party=data["to"],
        location=data.get("location"),
        notes=data.get("notes")
    )
    return jsonify({"msg": f"Product {data['product_id']} transferred (pending mining)"}), 201


@app.route("/update", methods=["POST"])
def update():
    data = request.json
    blockchain.update_location(
        product_id=data["product_id"],
        location=data["location"],
        notes=data.get("notes")
    )
    return jsonify({"msg": f"Product {data['product_id']} location updated (pending mining)"}), 201


@app.route("/mine", methods=["POST"])
def mine():
    block = blockchain.mine_pending_events()
    if not block:
        return jsonify({"msg": "No events to mine"}), 200
    return jsonify({"msg": "Block mined!", "block": block.to_dict()}), 200


@app.route("/chain", methods=["GET"])
def full_chain():
    return jsonify([b.to_dict() for b in blockchain.chain]), 200


@app.route("/product/<product_id>", methods=["GET"])
def product_state(product_id):
    state = blockchain.replay_state().get(product_id)
    if not state:
        return jsonify({"error": "Product not found"}), 404
    return jsonify({
        "product_id": product_id,
        "current_state": state
    }), 200


if __name__ == "__main__":
    app.run(port=5000, debug=True)
