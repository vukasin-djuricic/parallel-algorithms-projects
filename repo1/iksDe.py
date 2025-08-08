#TODO:
# treba procesu proslediti: najmanje id zadatka, id ulazne slike, putanja do izlazne slike
#ukoliko se prosledjuje id, u queue se mora ubaciti ceo registar, jer ne deli memoriju ?
# fali da se setuje finished za task
#trebaju se dodati conditioni koji ce cekati da se zavrsi obrada slike pre nego sto se obrise
#kao i oni koji trebaju da cekaju iz nekog razloga
#SAFE SHUTDOWN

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
import time
from tkinter import filedialog
from time import sleep


image_registry = {}
#format: {id: {"path": "path/to/image", "tasks": [task_id1, task_id2], "marked_for_deletion": False
# "filters": ["greyscale", "gaussian_blur"], "processing_time": 0.5, "size_before": 512, "size_after": 1024}}
task_registry = {}
#format: {task_id: {"id": task_id, "id_slike": image_id, "filter": "filter", "status": "cekanje", "condition":condition}}
exit_signal = threading.Event()
command_queue = mp.Queue()
image_counter = 0  # Brojac za ID-eve slika
task_counter = 0  # Brojac za ID-eve zadataka
mutex = threading.Lock()  # Mutex za sinhronizaciju pristupa registrima
delete_condition = threading.Condition()
completed_tasks_queue = mp.Queue()#queue za zavrsene zadatke


def load_JSON_file(json_path):
    try:
        with open(json_path) as f:
            params = json.load(f)
            print(f"Loaded JSON: {params.get('slika')}, {params.get('filter')}")
            #print(f"First param: {first_param}")
            return params.get('slika').strip(),params.get('filter').strip()
    except Exception as e:
        print(f"Failed to load JSON file: {e}")
#load_JSON_file(example.json)
        
def describe_image(image_id):
    #da li slika postoji u registru
    if image_id not in image_registry:
        command_queue.put(f"image {image_id} does not exist")
        return
    
    #prikupljanje informacija o slici
    with mutex:
        image_info = copy.deepcopy(image_registry[image_id])
    #ISTO da li stavimo kompletan ispis u mutex ili samo prikupljanje podataka
    string = f"Description of image: {image_id}\n"
    string += f" - Path: {image_info['path']}\n"
    string += f" - For deletion: {image_info['marked_for_deletion']}\n"
    string += f" - Applied filters: {image_info.get('filters', [])}\n"
    string += f" - Processing time: {image_info.get('processing_time')}\n"
    string += f" - Size before: {image_info.get('size_before')}\n"
    string += f" - Size after: {image_info.get('size_after')}\n"
    string += f" - Created by task: {image_info['created_by_task']}\n"
    string += f" - IMage used by tasks:\n"

    # Prikazivanje povezanih zadataka
    for task_id in image_info['tasks']:
        if task_id in task_registry:
            task_info = task_registry[task_id]
            string += f"   - Task ID: {task_info['id']}\n"
            string += f"     - Filter: {task_info['filter']}\n"
            string += f"     - Status: {task_info['status']}\n"
            string += f"     - Marked for deletion: {task_info['marked_for_deletion']}\n"
        else:
            string += f"   - Task ID: {task_id} not found in task registry.\n"
            #print(f"   - Task ID: {task_id} not found in task registry.")
    command_queue.put(string)


def list_images():
    if not image_registry:
        command_queue.put("empty")
        return
    string = "List of images:\n"
    for image_id, data in image_registry.items():
        string += f"id: {image_id}, path: {data['path']}"+"\n"
    command_queue.put(string)


def delete_image(image_id):
    if image_id not in image_registry:
        print(f"image {image_id} does not exist")
        return
    with mutex:
        image_registry[image_id]["marked_for_deletion"] = True
        tasks_to_wait = [task_registry[task_id] for task_id in image_registry[image_id]["tasks"]]

    for task in tasks_to_wait:
        with task['condition']:
            while task['status'] != "finished":#mogao je i if jer svaki  task ima svoj condition
                task['condition'].wait(timeout = 1)#ceka na nit da notify_all

    os.remove(image_registry[image_id]["path"])
    with mutex:
        del image_registry[image_id]
    print(f"Image: {image_id} is deleted")

def exit_command():#Komanda exit zaustavlja sve aktivne niti i procese na siguran način.
    exit_signal.set()
    shutdown()

def shutdown():
    pool.close()
    pool.join()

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
                threading.Thread(target=exit_command).start()
                #exit_signal.set()#da ne bi morao opet enter da se pritisne
            elif command:
                # nova nit za obradu komande
                threading.Thread(target=process_command, args=(command,)).start()
        except queue.Empty:
            continue  #nastavi petlju ako nema komandi u redu

def process_command(command):#za svaku komandu treba da postoji posebna nit
    #add, process, delete, list,describe, exit.
    """
        load_image("doge.png")
        greyscale(load_image("doge.png"))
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
        threading.Thread(target=list_images).start()
        #list_images()
    elif command.startswith("describe"):
        parts = command.split(" ", 1)
        #image_id = int(command.split(" ", 1)[1])
        if(len(parts) < 2):
            print("no image id provided")
            return
        image_id = int(parts[1].strip())
        threading.Thread(target=describe_image, args=(image_id,)).start()
        #describe_image(image_id)
    elif command.startswith("delete"):
        parts = command.split(" ", 1)
        #image_id = int(command.split(" ", 1)[1])
        if(len(parts) < 2):
            print("no image id provided")
            return
        image_id = int(parts[1].strip())
        threading.Thread(target=delete_image, args=(image_id,)).start()
        #delete_image(image_id)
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
    while not command_queue.empty():
        message = command_queue.get(timeout=1)
        print(message)
    #pass

#region Image processing

#najmanje id zadatka, id ulazne slike, putanja do izlazne slike
def new_process_function(origin_image_id, task_id, input_image_path,output_image_path, filter_):#ostali args bi bili suvisni ?!?!
    #procesiranje taska

    #print(f"in new_proces {task_registry[task_id]['status']},{task_registry[task_id]['id_slike']},{task_registry[task_id]['filter']}")
    #print(f"Processing image {image_registry[task_registry[task_id]['id_slike']]['path']}")
    print(f"{input_image_path},{filter_},{output_image_path}")
    start_time = time.time()
    image_array = load_image(input_image_path)
    #image_array = load_image(image_registry[task_registry[task_id]['id_slike']]['path'])
    if filter_ == "greyscale":
        processed_image = greyscale(image_array)
    elif filter_ == "gaussian_blur":
        processed_image = gaussian_blur(image_array)
    elif filter_ == "adjust_brightness":
        processed_image = adjust_brightness(image_array,2)#neka bude 2 jer sto da ne
    else:
        print(f"Unknown filter: {filter_}")
        return 0
    
    processed_image = Image.fromarray(processed_image)
    processed_image.save(f"./slike/{output_image_path}")
    #print("saved to " +os.path.abspath(f"./slike/{output_image_path}"))

    processing_time = time.time() - start_time
    size_before = os.path.getsize(input_image_path)
    size_after = os.path.getsize(f"./slike/{output_image_path}")

    #mora da se returnuje kao tuple da bismo uneli u registar sve informacije
    '''with mutex:
        image_registry[task_registry[task_id]['output_image_id']]['processing_time'] = processing_time
        image_registry[task_registry[task_id]['output_image_id']]['size_before'] = size_before
        image_registry[task_registry[task_id]['output_image_id']]['size_after'] = size_after'''
    #SIMULACIJA
    #sleep(20)#simulacija obrade slike (testira Condition. wait)
    print("saved to " +os.path.abspath(f"./slike/{output_image_path}"))
    return origin_image_id,task_id, processing_time, size_before, size_after
    '''
    image_array = load_image(input_image_path)
    if filter_ == "greyscale":
        processed_image = greyscale(image_array)
    elif filter_ == "gaussian_blur":
        processed_image = gaussian_blur(image_array)
    elif filter_ == "adjust_brightness":
        processed_image = adjust_brightness(image_array)
    else:
        print(f"Unknown filter: {filter_}")
        return
    #print(f"Task {task_id} finished")
    with mutex:
        task_registry[task_id]["status"] = "finished"
    #return processed_image'''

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

def greyscale(image_array):
    
    red_channel = image_array[..., 0]
    green_channel = image_array[..., 1]
    blue_channel = image_array[..., 2]

    # Ponderisane vrednosti za RGB komponente
    greyscale_image = (red_channel * 0.299 + green_channel * 0.587 + blue_channel * 0.114)
    tmp_image = Image.fromarray(greyscale_image)
    tmp_image.show()
    return greyscale_image.astype(np.uint8) #bez konverzije astype... ne moze da sacuva sliku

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
        image_registry[unique_id] = {
            "path": target_path,
            "created_by_task":None,
            "tasks": [],
            "marked_for_deletion": False,
            "filters": [],
            "processing_time": None,
            "size_before": None,
            "size_after": None
            }
    print(f"image: {unique_id} added at {target_path}")



def process_image(json_path):
    global task_counter
    global image_counter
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
        print("image is marked for deletion, cannot process")
        return
    
    # Wait if the image is being processed
    created_by_task = image_registry[id_slike]["created_by_task"]
    if created_by_task is not None:
        #task_to_wait = task_registry[created_by_task]
        with task_registry[created_by_task]['condition']:
            while task_registry[created_by_task]['status'] != "finished":
                task_registry[created_by_task]['condition'].wait(timeout = 1)
                #print("waiting")#SIMULACIJA
    #print("prosao wait")#SIMULACIJA
    with mutex:
        output_image_id = image_counter
        image_counter += 1
        condition = threading.Condition()
        task_registry[task_counter] = {
            "id": task_counter,
            "id_slike": id_slike,
            "filter": filter_,
            "status": "waiting",
            "marked_for_deletion": False,
            "condition": condition,
            "output_image_id": output_image_id
        }
        image_registry[output_image_id] = {
            "path": None,
            "created_by_task": task_counter,#u callbacku se vraca u queue pa setuje
            "tasks": [],
            "marked_for_deletion": False,
            "filters": image_registry[id_slike]["filters"] + [filter_],
            "processing_time": None,
            "size_before": None,
            "size_after": None
        }
        image_registry[id_slike]["tasks"].append(task_counter)
        task_counter += 1

    process_task(task_counter-1)

    #kada se sve zavrsi onda notify_all, sto bi trebalo da se desi u drugom procesu ?

    #with delete_condition:
    #    delete_condition.notify_all() # - izaziva
        

#Parametri funkcije koja izvršava obradu su najmanje id zadatka, id ulazne slike, putanja do izlazne slike.
def process_task(task_id):
    global pool
    #procesiranje taska
    #print(f"Processing task {task_id}")
    
    with mutex:
        task_info = task_registry[task_id]
        image_id = task_info["id_slike"]
        image_path = image_registry[image_id]["path"]
        filter_ = task_info["filter"]

#prosledjujemo registry i task_id, setujemo task na processing
#proces ubacuje u queue zavrsene zadatke
    with mutex:
        task_registry[task_id]["status"] = "processing"
        pool.apply_async(new_process_function, args=(image_id, task_id,image_path, f"output_{task_id}.png", filter_),callback=handle_success,error_callback=handle_error)


def handle_success(result):#task_id, processing_time, size_before, size_after):#prosledjujemo task_id

    with mutex:
        completed_tasks_queue.put(result)
        #task_registry[result]["status"] = "finished"


def handle_error(e):
    print("Error:", e)


def task_completion_thread():
    while not exit_signal.is_set():
        try:
            origin_image_id, task_id, processing_time, size_before, size_after = completed_tasks_queue.get(timeout=1)
            with mutex:
                output_path = os.path.join("./slike", f"output_{task_id}.png")
                image_registry[task_registry[task_id]['output_image_id']]['filters'] = image_registry[origin_image_id]['filters'] + [task_registry[task_id]['filter']]
                image_registry[task_registry[task_id]['output_image_id']]['processing_time'] = processing_time
                image_registry[task_registry[task_id]['output_image_id']]['size_before'] = size_before
                image_registry[task_registry[task_id]['output_image_id']]['size_after'] = size_after
                image_registry[task_registry[task_id]['output_image_id']]['path'] = output_path
                image_registry[task_registry[task_id]['id_slike']]['created_by_task'] = task_id
                task_registry[task_id]["status"] = "finished"
            with task_registry[task_id]['condition']:
                task_registry[task_id]['condition'].notify_all()
        except queue.Empty:
            sleep(5)#cekamo da korisnik unese komandu

if __name__ == "__main__":
    global pool
    pool = mp.Pool(mp.cpu_count())
    #main_thread = threading.Thread(target=main_command_thread)
    #main_thread.start()
    threading.Thread(target=task_completion_thread, daemon=True).start()
    main_command_thread()
    pool.close()
    pool.join()

