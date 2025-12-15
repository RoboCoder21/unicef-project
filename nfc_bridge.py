# ...existing code...
import sys
import time
from smartcard.System import readers
from smartcard.util import toHexString
from pythonosc import udp_client

# --- OSC Setup for Resolume ---
RESOLUME_IP = "127.0.0.1"
RESOLUME_PORT = 9001
client = udp_client.SimpleUDPClient(RESOLUME_IP, RESOLUME_PORT)

# OSC address used to trigger a column
CONNECT_PATH = "/composition/columns/{}/connect"
PLAY_PATH = "/composition/columns/{}/transport/play"  # optional explicit play

print(f"--- NFC to Resolume Bridge ---")
print(f"Sending OSC messages to Resolume at {RESOLUME_IP}:{RESOLUME_PORT}")

# Get the NFC reader
try:
    reader_list = readers()
    if not reader_list:
        print("ERROR: No smart card readers found. Is the reader connected and are drivers installed?")
        sys.exit()
    reader = reader_list[0]
    print(f"Using reader: {reader}")
except Exception as e:
    print(f"An error occurred finding the reader: {e}")
    sys.exit()

# --- UID to column mapping for place/remove ---
# Format: "UID": (column_on_place, column_on_remove)
uid_column_map = {
    "1DE0D9DA660000": (2, 1),
    "1D89FADA660000": (3, 1),
    "1D9F6BDB660000": (4, 1),
    "1D089DD9660000": (5, 1),
    "YOUR_CARD_5_UID": (6, 1),
    # Add more as needed
}

last_uid = None
current_columns = (None, None)
print("Waiting for card...")

while True:
    try:
        connection = reader.createConnection()
        connection.connect()

        # Get UID
        GET_UID_APDU = [0xFF, 0xCA, 0x00, 0x00, 0x00]
        data, sw1, sw2 = connection.transmit(GET_UID_APDU)

        if (sw1, sw2) == (0x90, 0x00):
            uid_hex = toHexString(data).replace(' ', '').upper()

            if uid_hex != last_uid:
                print(f"Card Detected: {uid_hex}")

                columns = uid_column_map.get(uid_hex)
                if columns:
                    col_place, col_remove = columns
                    # Send column trigger for "place"
                    client.send_message(CONNECT_PATH.format(col_place), [1.0])
                    client.send_message(PLAY_PATH.format(col_place), [1.0])
                    print(f"--> Placed: Triggered column {col_place} and sent play")
                    current_columns = columns
                else:
                    current_columns = (None, None)
                    print("Unknown card, no action.")

                last_uid = uid_hex

        else:
            # card removed
            if last_uid is not None and current_columns[1]:
                col_remove = current_columns[1]
                client.send_message(CONNECT_PATH.format(col_remove), [1.0])
                client.send_message(PLAY_PATH.format(col_remove), [1.0])
                print(f"Card removed --> Triggered column {col_remove} and sent play")
                last_uid = None
                current_columns = (None, None)

    except Exception as e:
        # likely card removal event; handle same as above
        if last_uid is not None and current_columns[1]:
            col_remove = current_columns[1]
            client.send_message(CONNECT_PATH.format(col_remove), [1.0])
            client.send_message(PLAY_PATH.format(col_remove), [1.0])
            print(f"Exception path: Card removed --> Triggered column {col_remove} and sent play")
            last_uid = None
            current_columns = (None, None)

    time.sleep(0.1)
# ...existing code...