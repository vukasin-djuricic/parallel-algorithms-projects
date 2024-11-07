import json
import argparse
import sys
from PIL import Image
import numpy as np
from scipy.ndimage import gaussian_filter
import multiprocessing as mp
import os #za kreiranje direktorijuma
import threading
import queue
import shutil #za kopiranje fajlova
import tkinter as tk #za otvaranje fajla
import copy
from tkinter import filedialog

image_registry = {}
#format: {id: {"path": "path/to/image", "tasks": [task_id1, task_id2], "marked_for_deletion": False}}
task_registry = {}
#format: {task_id: {"id": task_id, "id_slike": image_id, "filter": "filter", "status": "cekanje", "marked_for_deletion": False}}
exit_signal = threading.Event()
command_queue = queue.Queue()
image_counter = 0  # Brojac za ID-eve slika
task_counter = 0  # Brojac za ID-eve zadataka
mutex = threading.Lock()  # Mutex za sinhronizaciju pristupa registrima
delete_condition = threading.Condition()

def load_JSON_file(json_path):
    try:
        with open(json_path) as f:
            params = json.load(f)
            print(params.get('slika')+" "+params.get('filter'))
            #print(f"First param: {first_param}")
            return params.get('slika').strip(),params.get('filter').strip()
    except Exception as e:
        print(f"Failed to load JSON file: {e}")
#load_JSON_file(example.json)
        
def describe_image(image_id):
    #da li slika postoji u registru
    if image_id not in image_registry:
        print(f"image {image_id} does not exist")
        return
    
    #prikupljanje informacija o slici
    with mutex:
        image_info = copy.deepcopy(image_registry[image_id])
    #ISTO da li stavimo kompletan ispis u mutex ili samo prikupljanje podataka
    print(f"Description of image: {image_id}")
    print(f" - Path: {image_info['path']}")
    print(f" - For deletion: {image_info['marked_for_deletion']}")
    print(f" - Associated tasks:")

    # Prikazivanje povezanih zadataka
    for task_id in image_info['tasks']:
        if task_id in task_registry:
            task_info = task_registry[task_id]
            print(f"   - Task ID: {task_info['id']}")
            print(f"     - Filter: {task_info['filter']}")
            print(f"     - Status: {task_info['status']}")
            print(f"     - Marked for deletion: {task_info['marked_for_deletion']}")
        else:
            print(f"   - Task ID: {task_id} not found in task registry.")



def list_images():
    if not image_registry:
        print("empty")
        return

    for image_id, data in image_registry.items():
        print(f"id: {image_id}, path: {data['path']}")


def delete_image(image_id):
    if image_id not in image_registry:
        print(f"image {image_id} does not exist")
        return
    with mutex:
        image_registry[image_id]["marked_for_deletion"] = True
    
    
    flag_za_brisanje = False
    while flag_za_brisanje == False:
        flag_za_brisanje = True
        with mutex:
            tmp = image_registry[image_id]["tasks"]#jer lista moze da se menja
            for task_id in tmp:
                if(task_registry[task_id]["status"] != "finished"):
                    print("waiting for filters to apply: {image_id}")
                    flag_za_brisanje = False
            if not flag_za_brisanje:#da ustedimo malo performanse
                delete_condition.wait()

    os.remove(image_registry[image_id]["path"])
    del image_registry[image_id]
    print(f"Image: {image_id} is deleted")


def main_command_thread():
    # Inicijalizacija registara i potrebnih niti/procesa
    global image_registry
    image_registry = {}
    global task_registry
    task_registry = {}


    while not exit_signal.is_set():
        #periodično proverava da li postoji tekst za ispis na komandnoj liniji
        check_and_print_messages()

        try:
            #Blokira se dok se ne unese komanda, prvo resenje je bilo da imamo daemon thread koji ceka na komande,
            #ali pravi problem u kombinaciji sa tkinterom, pa je ovo resenje bolje
            
            command = input()#Enter command: ")

            if command == "add":
                # MORA U GLAVNOJ NITI JER TKINTER NA MACOS SE PODRAZUMEVA Da MORA NA MAINTHREAD !!!!
                file_path = select_image()
                if file_path:
                    threading.Thread(target=process_command, args=(f"add:{file_path}",)).start()
                else:
                    print("No image selected.")
            elif command == "exit":
                print("Exiting...")
                exit_signal.set()#da ne bi morao opet enter da se pritisne
            elif command:
                # nova nit za obradu komande
                threading.Thread(target=process_command, args=(command,)).start()
        except queue.Empty:
            continue  #nastavi petlju ako nema komandi u redu

def process_command(command):#za svaku komandu treba da postoji posebna nit
    #add, process, delete, list,describe, exit.
    """
        load_image("doge.png")
        grayscale(load_image("doge.png"))
        gaussian_blur(load_image("doge.png"))
        adjust_brightness(load_image("doge.png"), 2)
        """
    if command.startswith("add:"):
        file_path = command.split(":", 1)[1]#uzima 2. el niza
        threading.Thread(target = add_image, args=(file_path,)).start()
    elif command.startswith("process"):
        parts = command.split(" ", 1)
        threading.Thread(target=process_image, args=(parts[1].strip(),)).start()
    elif command == "list":
        list_images()
    elif command.startswith("describe"):
        parts = command.split(" ", 1)
        #image_id = int(command.split(" ", 1)[1])
        if(len(parts) < 2):
            print("no image id provided")
            return
        image_id = int(parts[1].strip())
        describe_image(image_id)
    elif command.startswith("delete"):
        parts = command.split(" ", 1)
        #image_id = int(command.split(" ", 1)[1])
        if(len(parts) < 2):
            print("no image id provided")
            return
        image_id = int(parts[1].strip())
        delete_image(image_id)
    else:
        print(f"Unknown command: {command}")

    #elif command == "exit":
    #    print("Exiting...")
    #    exit_signal.set()
        

def select_image():
    root = tk.Tk()
    root.withdraw()  # sakrij root window
    file_path = filedialog.askopenfilename(
        title="Select an image",
        filetypes=[
            #("Image Files", "*.png *.jpg *.jpeg *.bmp *.gif"),
            ("All Files", "*.*"),
            ("All Files", "*.*")
        ]
    )
    return file_path




def check_and_print_messages():
    #QUEUE
    #(stiže od komandi list i describe kroz poseban red za poruke (Queue)).
    pass

#region Image processing
def load_image(image_path):
    image = Image.open(image_path)
    #image.show()
    return np.array(image)
#image_array = load_image("example.png")

def adjust_brightness(image_array, factor=1.0):
    mean_intensity = np.mean(image_array, axis=(0, 1), keepdims=True)  # Računanje srednje vrednosti piksela
    image_array = (image_array - mean_intensity) * factor + mean_intensity  # Skaliranje prema srednjoj vrednosti

    
    # Ručno implementirani clamp
    adjusted_image = np.where(image_array < 0, 0, image_array)  # Postavljanje vrednosti ispod 0 na 0
    adjusted_image = np.where(adjusted_image > 255, 255, adjusted_image)  # Postavljanje vrednosti iznad 255 na 255
    

    # Osiguravamo da vrednosti ostanu između 0 i 255
    adjusted_image = np.clip(image_array, 0, 255).astype(np.uint8)

    tmp_image = Image.fromarray(adjusted_image)
    tmp_image.show()

    return adjusted_image.astype(np.uint8)

def grayscale(image_array):
    red_channel = image_array[..., 0]
    green_channel = image_array[..., 1]
    blue_channel = image_array[..., 2]

    # Ponderisane vrednosti za RGB komponente
    grayscale_image = (red_channel * 0.299 + green_channel * 0.587 + blue_channel * 0.114)
    tmp_image = Image.fromarray(grayscale_image)
    tmp_image.show()
    #tmp_image.save("grayscale.png")
    return grayscale_image.astype(np.uint8) #

def gaussian_blur(image_array, sigma=1):
    # Primena Gaussian blur na R, G, B kanale
    red_channel = gaussian_filter(image_array[..., 0], sigma=sigma)
    green_channel = gaussian_filter(image_array[..., 1], sigma=sigma)
    blue_channel = gaussian_filter(image_array[..., 2], sigma=sigma)

    # Kombinovanje kanala nazad u jednu sliku
    blurred_image = np.zeros_like(image_array)
    blurred_image[..., 0] = red_channel
    blurred_image[..., 1] = green_channel
    blurred_image[..., 2] = blue_channel

    # Ukoliko nam postoji i alfa kanal,
    # potrebno je da i njega iskombinujemo kako bismo dobili RGBA kao što je bilo u originalnoj slici
    if image_array.shape[-1] == 4:
        alpha_channel = image_array[..., 3]
        blurred_image[..., 3] = alpha_channel

    blurred_image = np.clip(blurred_image, 0, 255)

    tmp_image = Image.fromarray(blurred_image)
    tmp_image.show()

    # Osigurajte da su vrednosti u validnom opsegu
    return blurred_image.astype(np.uint8)
#endregion


def add_image(image_path):
    global image_counter
    target_directory = "./slike"
    if not os.path.exists(target_directory):
        os.makedirs(target_directory)  # Kreiraj direktorijum ako ne postoji
    

    with mutex:
        unique_id = image_counter
        image_counter += 1#jer moze i proces da dodaje sliku
    
    target_path = os.path.join(target_directory, f"{unique_id}_{os.path.basename(image_path)}")#dodaj ID u ime slike
    shutil.copy(image_path, target_path)  # Kopiraj sliku

    with mutex:
        image_registry[unique_id] = {"path": target_path,"created_by_task":"", "tasks": [], "marked_for_deletion": False}
    print(f"image: {unique_id} added at {target_path}")



def process_image(json_path):
    global task_counter
    #treba samo da doda u listu takskova
    try:
        id_slike_str, filter_ = load_JSON_file(json_path)
    except Exception as e:
        print("JSON error: ", e)
        return
    #print(f"Processing image {id_slike},{type(id_slike)} with filter {filter_},{type(filter_)}")
    #print(type(image_registry),type(image_registry.keys()))
    id_slike = int(id_slike_str)
    if(id_slike not in image_registry):
        print("image does not exist")
        return
    if(image_registry[id_slike]["marked_for_deletion"]):
        print("image is marked for deletion")
        return
    with mutex:
        task_registry[task_counter] = {"id":task_counter, "id_slike": id_slike, "filter": filter_,"status":"waiting", "marked_for_deletion": False}
        image_registry[id_slike]["tasks"].append(task_counter)
        task_counter += 1

    #kada se sve zavrsi onda notify_all, sto bi trebalo da se desi u drugom procesu ?

    #with delete_condition:
    #    delete_condition.notify_all() # - izaziva

if __name__ == "__main__":
    
    #main_thread = threading.Thread(target=main_command_thread)
    #main_thread.start()
    main_command_thread()

