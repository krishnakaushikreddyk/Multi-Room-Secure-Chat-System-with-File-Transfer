import socket
import ssl
import threading
import base64

HOST = "127.0.0.1"
PORT = 5000

clients = {}  # username: connection
rooms = {}    # room_name: set(usernames)
room_seq = {} # room_name: current_message_count
lock = threading.Lock()

def send(conn, msg):
    """Encodes message to Base64 and appends a newline delimiter."""
    try:
        encoded_msg = base64.b64encode(msg.encode()) + b"\n"
        conn.send(encoded_msg)
    except Exception as e:
        print(f"Send error: {e}")

def broadcast_rooms():
    """Sends the current list of active rooms to all connected clients."""
    with lock:
        room_list = ",".join(rooms.keys())
        for user, conn in clients.items():
            send(conn, f"ROOMS|{room_list}")

def handle_client(conn, addr):
    username = None
    try:
        # Initial username handshake
        username = conn.recv(1024).decode().strip()
        with lock:
            clients[username] = conn
        
        print(f"User '{username}' connected from {addr}")
        broadcast_rooms()

        buffer = b""
        while True:
            data = conn.recv(4096)
            if not data:
                break
            
            buffer += data
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                try:
                    decoded = base64.b64decode(line).decode()
                    parts = decoded.split("|")
                    command = parts[0]

                    if command == "JOIN":
                        room = parts[1].lower()
                        with lock:
                            rooms.setdefault(room, set()).add(username)
                            room_seq.setdefault(room, 0)
                        broadcast_rooms()

                    elif command == "MSG":
                        room, sender, message = parts[1].lower(), parts[2], parts[3]
                        with lock:
                            room_seq[room] += 1
                            seq = room_seq[room]
                        
                        out_msg = f"MSG|{room}|{seq}|{sender}|{message}"
                        for user in rooms.get(room, []):
                            if user in clients:
                                send(clients[user], out_msg)

                    elif command in ["FILE_START", "FILE_CHUNK", "FILE_END"]:
                        room = parts[1].lower()
                        # Forward file data to everyone in the room except the sender
                        for user in rooms.get(room, []):
                            if user != username and user in clients:
                                send(clients[user], decoded)

                except Exception as e:
                    print(f"Protocol error: {e}")

    except Exception as e:
        print(f"Connection error with {username}: {e}")
    finally:
        with lock:
            if username in clients:
                del clients[username]
            for r in rooms.values():
                r.discard(username)
        conn.close()
        print(f"User '{username}' disconnected.")

def start_server():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    # Ensure these files exist in your directory!
    context.load_cert_chain(certfile="server.crt", keyfile="server.key")

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((HOST, PORT))
    sock.listen(5)

    print(f"🔐 SSL Server listening on {HOST}:{PORT}...")

    while True:
        try:
            client, addr = sock.accept()
            secure_conn = context.wrap_socket(client, server_side=True)
            threading.Thread(target=handle_client, args=(secure_conn, addr), daemon=True).start()
        except Exception as e:
            print(f"Accept error: {e}")

if __name__ == "__main__":
    start_server()