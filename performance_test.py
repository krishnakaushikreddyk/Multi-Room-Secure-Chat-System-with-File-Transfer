import socket
import ssl
import threading
import time
import base64

# Configuration
HOST = "127.0.0.1"
PORT = 5000
NUM_CLIENTS = 20  # Total bots to spawn
ROOM_NAME = "test_room"

# Metrics storage
latencies = []
lock = threading.Lock()

def run_bot(bot_id):
    """Simulates a single chat client."""
    try:
        # 1. SSL Setup (Matching your client logic)
        context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE

        with socket.create_connection((HOST, PORT)) as sock:
            with context.wrap_socket(sock, server_hostname="localhost") as ssock:
                # 2. Handshake: Send Username
                username = f"Bot_{bot_id}"
                ssock.send(f"{username}\n".encode())
                
                # 3. Join Room
                join_cmd = base64.b64encode(f"JOIN|{ROOM_NAME}|{username}".encode()) + b"\n"
                ssock.send(join_cmd)
                time.sleep(0.5) # Wait for server to process join

                # 4. Benchmarking Messages
                for i in range(5):
                    start_time = time.time()
                    
                    # Prepare and send message
                    msg_content = f"Stress Test Message {i}"
                    payload = base64.b64encode(f"MSG|{ROOM_NAME}|{username}|{msg_content}".encode()) + b"\n"
                    ssock.send(payload)
                    
                    # Log the time it took to push the data to the buffer
                    end_time = time.time()
                    with lock:
                        latencies.append(end_time - start_time)
                    
                    time.sleep(0.2) # Simulate human typing delay

                print(f"✅ {username} completed test.")

    except Exception as e:
        print(f"❌ {username} error: {e}")

if __name__ == "__main__":
    print(f"🚀 Starting Stress Test: {NUM_CLIENTS} clients on {HOST}:{PORT}")
    threads = []
    
    total_start = time.time()

    # Create and start threads
    for i in range(NUM_CLIENTS):
        t = threading.Thread(target=run_bot, args=(i,))
        t.start()
        threads.append(t)

    # Wait for all bots to finish
    for t in threads:
        t.join()

    total_end = time.time()

    # --- REPORT GENERATION ---
    print("\n" + "="*30)
    print("      PERFORMANCE REPORT")
    print("="*30)
    print(f"Total Clients:         {NUM_CLIENTS}")
    print(f"Total Test Time:      {total_end - total_start:.2f} seconds")
    
    if latencies:
        avg_lat = (sum(latencies) / len(latencies)) * 1000 # Convert to ms
        print(f"Avg Message Latency:  {avg_lat:.2f} ms")
    
    print(f"Successful Threads:   {len(latencies)//5}")
    print("="*30)