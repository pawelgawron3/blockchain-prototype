import sys
from flask import Flask, jsonify, request
from time import time
import hashlib
import json
import requests
from urllib.parse import urlparse

class Blockchain:
    def __init__(self, node_identifier):
        self.pg_blocks = []
        self.pg_current_transactions = []
        self.node_identifier = str(node_identifier)
        self.pg_nodes = set()

    def pg_add_transaction(self, sender, receiver, amount):
        if amount <= 0:
            raise ValueError("The amount of money in transaction has to be greater than 0!")

        transaction = {
            "sender": sender,
            "recipient": receiver,
            "amount": amount
        }

        self.pg_current_transactions.append(transaction)

        return len(self.pg_blocks)

    def pg_add_block(self, nonce=60076):
        if len(self.pg_blocks) == 0:
            block = {
                "index": 0,
                "timestamp": time(),
                "transactions": [],
                "nonce": nonce,
                "previous_hash": "Gawron",
                "merkle_root": self.pg_merkle_root(
                    self.pg_current_transactions
                ),
            }

        else:
            lastBlock = self.pg_get_last_block()
            previous_hash = lastBlock["hash"]

            block = {
                "index": len(self.pg_blocks),
                "timestamp": time(),
                "transactions": self.pg_current_transactions.copy(),
                "nonce": 0,
                "previous_hash": previous_hash,
                "merkle_root": self.pg_merkle_root(
                    self.pg_current_transactions
                ),
            }

            # Proof of Work
            while True:
                hash_value = self.pg_hash(block)

                if hash_value.endswith("0000"):
                    break

                block["nonce"] += 1

        block["hash"] = self.pg_hash(block)

        self.pg_blocks.append(block)
        self.pg_current_transactions = []

        return block

    def pg_get_last_block(self):
        if not self.pg_blocks:
            return None

        return self.pg_blocks[-1]

    def pg_hash(self, block):
        data = {
            key: value for key, value in block.items() if key != "hash"
        }

        block_string = json.dumps(data, sort_keys=True)
        block_encoded = block_string.encode()

        return hashlib.sha256(block_encoded).hexdigest()

    def pg_validChain(self, chain):
        if not isinstance(chain, list) or len(chain) == 0:
            return False

        for i, block in enumerate(chain):

            required_fields = [
                "index",
                "timestamp",
                "transactions",
                "nonce",
                "previous_hash",
                "merkle_root",
                "hash"
            ]

            if not isinstance(block, dict):
                return False

            if not all(field in block for field in required_fields):
                return False

            # Is hash still valid?
            if self.pg_hash(block) != block["hash"]:
                return False

            calculated_merkle = self.pg_merkle_root(
                block["transactions"]
            )

            # Is Merkle Root still valid?
            if calculated_merkle != block["merkle_root"]:
                return False

            if i == 0:
                if block["nonce"] != 60076:
                    return False

                if block["previous_hash"] != "Gawron":
                    return False

            else:
                # Check Proof of Work
                if not block["hash"].endswith("0000"):
                    return False

                # Check connection with a previous block
                previous_block = chain[i - 1]
                if block["previous_hash"] != previous_block["hash"]:
                    return False

        return True

    def pg_registerNode(self, address, node_identifier):
        parsed_url = urlparse(address)

        if not parsed_url.scheme:
            address = "https://" + address
            parsed_url = urlparse(address)

        self.pg_nodes.add(
            (f"{parsed_url.scheme}://{parsed_url.netloc}",
             str(node_identifier))
        )

    def pg_resolveConflicts(self):
        new_chain = None
        max_length = len(self.pg_blocks)

        for node_address, node_identifier in self.pg_nodes:
            try:
                response = requests.get(
                    f"{node_address}/chain",
                    timeout=5
                )

                if response.status_code != 200:
                    continue

                data = response.json()

                length = data["length"]
                chain = data["chain"]

                # Check if received chain is longer
                if length > max_length and len(chain) == length:

                    # Validate received chain
                    if self.pg_validChain(chain):
                        max_length = length
                        new_chain = chain

            except (requests.RequestException, ValueError, KeyError):
                continue

        # Replace current chain if a longer valid chain was found
        if new_chain is not None:
            self.pg_blocks = new_chain
            self.pg_current_transactions = []

            return True

        return False        

    def pg_merkle_root(self, transactions):
        if not transactions:
            return hashlib.sha256(b"").hexdigest()

        # Hash each transaction
        hashes = []

        for transaction in transactions:
            transaction_string = json.dumps(
                transaction,
                sort_keys=True
            )
            transaction_hash = hashlib.sha256(
                transaction_string.encode()
            ).hexdigest()

            hashes.append(transaction_hash)

        # Build Merkle Tree
        while len(hashes) > 1:
            if len(hashes) % 2 != 0:
                hashes.append(hashes[-1])

            new_level = []

            for i in range(0, len(hashes), 2):
                combined = (
                    bytes.fromhex(hashes[i]) +
                    bytes.fromhex(hashes[i + 1])
                )

                new_hash = hashlib.sha256(combined).hexdigest()
                new_level.append(new_hash)

            hashes = new_level

        return hashes[0]


    def pg_display_chain(self):
        for block in self.pg_blocks:
            print(f"\n--- Block {block['index']} ---")
            print(f"Time: {block['timestamp']}")
            print(f"Transactions: {block['transactions']}")
            print(f"Nonce: {block['nonce']}")
            print(f"Previous hash: {block['previous_hash']}")
            print(f"Hash: {block['hash']}")
            print(f"Merkle Root: {block['merkle_root']}")
            print(
                f"Hash ends with '0000': "
                f"{block['hash'].endswith('0000')}"
            )

app = Flask(__name__)

node_identifier = sys.argv[2] if len(sys.argv) > 2 else "0"

pg_blockchain = Blockchain(node_identifier)
    
# The creation of genesis block
pg_blockchain.pg_add_block()

@app.route("/chain", methods=["GET"])
def pg_get_chain():
    return jsonify({
        "chain": pg_blockchain.pg_blocks,
        "length": len(pg_blockchain.pg_blocks)
    })

@app.route("/mine", methods=["POST"])
def pg_mine():
    if not pg_blockchain.pg_current_transactions:
        return jsonify({
            "error": "No transactions available to mine!"
        }), 400

    data = request.get_json() or {}
    reward = data.get("reward", 10)

    # Add mining reward
    pg_blockchain.pg_add_transaction(
        "MINING", "Miner", reward
    )

    pg_block = pg_blockchain.pg_add_block()

    return jsonify({
        "message": "New block mined successfully!",
        "block": pg_block,
        "index": pg_block["index"],
        "length": len(pg_blockchain.pg_blocks)
    }), 200


@app.route("/transactions/new", methods=["POST"])
def pg_new_transaction():
    data = request.get_json()

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON data"}), 400

    required_fields = ["sender", "receiver", "amount"]

    if not all(field in data for field in required_fields):
        return jsonify({"error": "Missing transaction fields"}), 400

    sender = data["sender"]
    receiver = data["receiver"]
    amount = data["amount"]

    if not isinstance(amount, (int, float)) or amount <= 0:
        return jsonify({"error": "Amount must be a positive number"}), 400

    # Add transaction to mempool
    pg_blockchain.pg_add_transaction(sender, receiver, amount)

    return jsonify({
        "message": "Transaction added successfully!",
        "transaction": pg_blockchain.pg_current_transactions[-1],
        "pending_transactions": len(pg_blockchain.pg_current_transactions)
    }), 201

@app.route("/nodes/register", methods=["POST"])
def pg_register_nodes():
    data = request.get_json()

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON data"}), 400

    nodes = data.get("nodes")
    node_identifier = data.get("node_identifier")

    if not isinstance(nodes, list) or not nodes:
        return jsonify({"error": "No nodes provided"}), 400

    if node_identifier is None or str(node_identifier).strip() == "":
        return jsonify({"error": "Missing node identifier"}), 400

    try:
        for node in nodes:
            pg_blockchain.pg_registerNode(
                node,
                node_identifier
            )

    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 400

    return jsonify({
        "message": "New nodes registered successfully",
        "total_nodes": len(pg_blockchain.pg_nodes),
        "nodes": [
            {
                "address": address,
                "node_identifier": identifier
            }
            for address, identifier in pg_blockchain.pg_nodes
        ]
    }), 201

@app.route("/nodes/resolve", methods=["GET"])
def pg_consensus():
    replaced = pg_blockchain.pg_resolveConflicts()

    if replaced:
        message = "Our chain was replaced!"
    else:
        message = "Our chain is still the same!"

    return jsonify({
        "message": message,
        "replaced": replaced,
        "chain": pg_blockchain.pg_blocks,
        "length": len(pg_blockchain.pg_blocks)
    }), 200

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000

    app.run(
        host="127.0.0.1",
        port=port,
        debug=False
    )