import json
import argparse
import sys
from PIL import Image
import numpy as np
from scipy.ndimage import gaussian_filter

malo_poveci_commit = "jak iskreno"
print(malo_poveci_commit)

def process_command(command):
    if command == "komanda1":
        print(f"Ovo je prva komanda: {command}.")
    elif command == "kraj":
        sys.exit(0)
    else:
        print(f"Nepoznata komanda: {command}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Obrada komandi.")
    parser.add_argument('command', type=str, help='Komanda koju želite da izvršite.')

    args = parser.parse_args()
    process_command(args.command)

def grayscale(image_array):
    red_channel = image_array[..., 0]
    green_channel = image_array[..., 1]
    blue_channel = image_array[..., 2]

    # Ponderisane vrednosti za RGB komponente
    grayscale_image = (red_channel * 0.299 + green_channel * 0.587 + blue_channel * 0.114)
    return grayscale_image.astype(np.uint8)

# Napomena: prikazujemo samo 1 kanal kao izlaz

# sigma: Vrednost standardne devijacije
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

    # Osigurajte da su vrednosti u validnom opsegu
    return blurred_image.astype(np.uint8)

def adjust_brightness(image_array, factor=1.0):
    mean_intensity = np.mean(image_array, axis=(0, 1), keepdims=True)  # Računanje srednje vrednosti piksela
    image_array = (image_array - mean_intensity) * factor + mean_intensity  # Skaliranje prema srednjoj vrednosti

    '''
    # Ručno implementirani clamp
    adjusted_image = np.where(image_array < 0, 0, image_array)  # Postavljanje vrednosti ispod 0 na 0
    adjusted_image = np.where(adjusted_image > 255, 255, adjusted_image)  # Postavljanje vrednosti iznad 255 na 255
    '''

    # Osiguravamo da vrednosti ostanu između 0 i 255
    adjusted_image = np.clip(image_array, 0, 255)

    return adjusted_image.astype(np.uint8)

def load_image(image_path):
    image = Image.open(image_path)
    return np.array(image)
#image_array = load_image("example.png")

def load_JSON_file(json_path):
    with open(json_path) as f:
        params = json.load(f)
        print(params)
        first_param = params.get('first')
        print(f"First param: {first_param}")

load_JSON_file("example.json")