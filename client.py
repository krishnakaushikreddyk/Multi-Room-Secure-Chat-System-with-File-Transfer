import socket
import ssl
import threading
import tkinter as tk
from tkinter import simpledialog, filedialog
import base64

HOST = "127.0.0.1"
PORT = 5000

def encrypt(msg):
    return base64.b64encode(msg.encode())

def decrypt(msg_bytes):
    return base64.b64decode(msg_bytes).decode()

# SSL setup
context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
context.check_hostname = False
context.verify_mode = ssl.CERT_NONE # For self-signed certs; change for production
# context.load_verify_locations("server.crt") 

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
secure_sock = context.wrap_socket(sock, server_hostname="localhost")
secure_sock.connect((HOST, PORT))

# GUI Setup
root = tk.Tk()
root.title("🔐 Secure Multi-Room Chat")
root.geometry("800x600")

username = simpledialog.askstring("Username", "Enter your name:", parent=root)
if not username:
    root.destroy()
    exit()

secure_sock.send(f"{username}\n".encode())

current_room = None
file_buffer = {} # (sender, filename): bytes

# Layout
main_frame = tk.Frame(root)
main_frame.pack(fill=tk.BOTH, expand=True)

left = tk.Frame(main_frame, width=150, bg="#f0f0f0")
left.pack(side=tk.LEFT, fill=tk.Y)
tk.Label(left, text="Active Rooms", bg="#f0f0f0", font=('Arial', 10, 'bold')).pack(pady=5)
room_list = tk.Listbox(left)
room_list.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

right = tk.Frame(main_frame)
right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
chat_box = tk.Text(right, state=tk.DISABLED, wrap=tk.WORD)
chat_box.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

entry = tk.Entry(root)
entry.pack(fill=tk.X, padx=5, pady=5)
entry.bind("<Return>", lambda e: send_message())

# Functions
def join_room():
    global current_room
    room = simpledialog.askstring("Room", "Enter room name:")
    if room:
        room = room.lower()
        current_room = room
        secure_sock.send(encrypt(f"JOIN|{room}|{username}") + b"\n")
        safe_insert(f"*** Joined room: {room} ***\n")

def send_message():
    if not current_room:
        safe_insert("! Please join a room first.\n")
        return
    msg = entry.get()
    if msg:
        secure_sock.send(encrypt(f"MSG|{current_room}|{username}|{msg}") + b"\n")
        entry.delete(0, tk.END)

def send_file():
    if not current_room:
        safe_insert("! Join a room first!\n")
        return
    path = filedialog.askopenfilename()
    if not path: return
    
    filename = path.split("/")[-1]
    secure_sock.send(encrypt(f"FILE_START|{current_room}|{username}|{filename}") + b"\n")

    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024)
            if not chunk: break
            chunk_b64 = base64.b64encode(chunk).decode()
            secure_sock.send(encrypt(f"FILE_CHUNK|{current_room}|{username}|{chunk_b64}") + b"\n")

    secure_sock.send(encrypt(f"FILE_END|{current_room}|{username}|{filename}") + b"\n")
    safe_insert(f"You sent file: {filename}\n")

def update_rooms(rooms):
    room_list.delete(0, tk.END)
    for r in rooms:
        if r: room_list.insert(tk.END, r)

def safe_insert(msg):
    chat_box.config(state=tk.NORMAL)
    chat_box.insert(tk.END, msg)
    chat_box.see(tk.END)
    chat_box.config(state=tk.DISABLED)

def receive():
    byte_buffer = b""
    while True:
        try:
            data = secure_sock.recv(4096)
            if not data: break
            byte_buffer += data

            while b"\n" in byte_buffer:
                line, byte_buffer = byte_buffer.split(b"\n", 1)
                decoded = decrypt(line)
                parts = decoded.split("|")

                if parts[0] == "ROOMS":
                    root.after(0, update_rooms, parts[1].split(","))

                elif parts[0] == "MSG":
                    _, room, seq, sender, msg = parts
                    root.after(0, safe_insert, f"[{room}] {sender}: {msg}\n")

                elif parts[0] == "FILE_START":
                    _, room, sender, filename = parts
                    file_buffer[(sender, filename)] = b""

                elif parts[0] == "FILE_CHUNK":
                    _, room, sender, chunk_b64 = parts
                    # Match by sender since one sender usually sends one file at a time
                    for key in list(file_buffer.keys()):
                        if key[0] == sender:
                            file_buffer[key] += base64.b64decode(chunk_b64)

                elif parts[0] == "FILE_END":
                    _, room, sender, filename = parts
                    key = (sender, filename)
                    if key in file_buffer:
                        with open("recv_" + filename, "wb") as f:
                            f.write(file_buffer[key])
                        root.after(0, safe_insert, f"📁 {sender} sent file: {filename}\n")
                        del file_buffer[key]
        except:
            break

# Buttons
btn_frame = tk.Frame(root)
btn_frame.pack(pady=5)
tk.Button(btn_frame, text="Join Room", command=join_room).pack(side=tk.LEFT, padx=5)
tk.Button(btn_frame, text="Send Message", command=send_message).pack(side=tk.LEFT, padx=5)
tk.Button(btn_frame, text="Send File", command=send_file).pack(side=tk.LEFT, padx=5)

threading.Thread(target=receive, daemon=True).start()
root.mainloop()