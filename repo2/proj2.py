from PIL import Image
import numpy as np

import cifar10
from functools import reduce
from itertools import starmap
import matplotlib.pyplot as plt
import math

#konstanta za broj binova
NUM_BINS = 8

def calculate_normalized_bins_histograms_withPath_(image_path):
    image = Image.open(image_path)

    #pretvaramo sliku u RGB format(ako nije vec u tom formatu)
    image = image.convert('RGB')

    width, height = image.size

    #dimenzije svakog bina(raspon vrednosti u jednom binu, koliki interval gledamo u odnosu na broj binova)
    bin_size = 256 // NUM_BINS

    #inicijalizujemo histograme za R, G i B komponente
    r_hist = np.zeros(NUM_BINS, dtype=np.float32)
    g_hist = np.zeros(NUM_BINS, dtype=np.float32)
    b_hist = np.zeros(NUM_BINS, dtype=np.float32)

    img_array = np.array(image)
    rArr, gArr, bArr = img_array[..., 0], img_array[..., 1], img_array[..., 2]

    #flatten da bismo mogli u map da koristimo process_pixel
    r_flattened = rArr.flatten()
    g_flattened = gArr.flatten()
    b_flattened = bArr.flatten()

    def process_pixel(pixel_data):
        r, g, b = pixel_data
        r_bin = r // bin_size
        g_bin = g // bin_size
        b_bin = b // bin_size
        return r_bin, g_bin, b_bin
    
    def update_histograms(acc, bin):
        r_hist_acc, g_hist_acc, b_hist_acc = acc
        r_bin, g_bin, b_bin = bin
        r_hist_acc[r_bin] += 1
        g_hist_acc[g_bin] += 1
        b_hist_acc[b_bin] += 1
        return r_hist_acc, g_hist_acc, b_hist_acc
    
    #map za svaki piksel
    bins = map(process_pixel, zip(r_flattened, g_flattened, b_flattened))
    r_hist, g_hist, b_hist = reduce(update_histograms,bins, (r_hist, g_hist, b_hist))

    #iteracija kroz piksele slike
    '''for y in range(height):
        for x in range(width):
            r, g, b = image.getpixel((x, y))

            #izracunavamo indeks odgovarajuceg bina
            r_bin = r // bin_size
            g_bin = g // bin_size
            b_bin = b // bin_size

            #povecavamo vrednost u odgovarajucem binu
            r_hist[r_bin] += 1
            g_hist[g_bin] += 1
            b_hist[b_bin] += 1'''

    #normalizacija histograma(podela sa ukupnim brojem piksela)
    total_pixels = width * height
    r_hist /= total_pixels
    g_hist /= total_pixels
    b_hist /= total_pixels

    #vracamo rezultat kao numpy matricu
    return np.stack([r_hist, g_hist, b_hist], axis=0)


def calculate_normalized_bins_histograms(rArr,gArr,bArr):
    

    width, height = 32, 32

    #dimenzije svakog bina(raspon vrednosti u jednom binu, koliki interval gledamo u odnosu na broj binova)
    bin_size = 256 // NUM_BINS

    #inicijalizujemo histograme za R, G i B komponente
    r_hist = np.zeros(NUM_BINS, dtype=np.float32)
    g_hist = np.zeros(NUM_BINS, dtype=np.float32)
    b_hist = np.zeros(NUM_BINS, dtype=np.float32)


    #flatten da bismo mogli u map da koristimo process_pixel
    r_flattened = rArr.flatten()
    g_flattened = gArr.flatten()
    b_flattened = bArr.flatten()

    def process_pixel(pixel_data):
        r, g, b = pixel_data
        r_bin = r // bin_size
        g_bin = g // bin_size
        b_bin = b // bin_size
        return r_bin, g_bin, b_bin
    
    def update_histograms(acc, bin):
        r_hist_acc, g_hist_acc, b_hist_acc = acc
        r_bin, g_bin, b_bin = bin
        r_hist_acc[r_bin] += 1
        g_hist_acc[g_bin] += 1
        b_hist_acc[b_bin] += 1
        return r_hist_acc, g_hist_acc, b_hist_acc
    
    #map za svaki piksel
    bins = map(process_pixel, zip(r_flattened, g_flattened, b_flattened))
    r_hist, g_hist, b_hist = reduce(update_histograms,bins, (r_hist, g_hist, b_hist))

    #iteracija kroz piksele slike
    '''for y in range(height):
        for x in range(width):
            r, g, b = rArr[x][y],gArr[x][y],bArr[x][y]

            #izracunavamo indeks odgovarajuceg bina
            r_bin = r // bin_size
            g_bin = g // bin_size
            b_bin = b // bin_size

            #povecavamo vrednost u odgovarajucem binu
            r_hist[r_bin] += 1
            g_hist[g_bin] += 1
            b_hist[b_bin] += 1'''

    #normalizacija histograma(podela sa ukupnim brojem piksela)
    total_pixels = width * height
    r_hist /= total_pixels
    g_hist /= total_pixels
    b_hist /= total_pixels

    #vracamo rezultat kao numpy matricu
    return np.stack([r_hist, g_hist, b_hist], axis=0)

def euclid_norm(vector): #koren(suma kvadrata)
    #kvadriranje
    squared_elements = map(lambda x: x**2, vector)
    #sumiranje
    sum_of_squares = reduce(lambda acc, x: acc + x, squared_elements)
    #koren suma
    return math.sqrt(sum_of_squares)

def cosine_similarity(hist1, hist2):
    # flattenovanje histogram matrica u 1D nizove
    flat_hist1 = hist1.flatten()
    flat_hist2 = hist2.flatten()
    #flat_hist1 = reduce(lambda acc, row: acc + row, hist1, [])
    #flat_hist2 = reduce(lambda acc, row: acc + row, hist1, [])

    #dot_product = np.dot(flat_hist1, flat_hist2)  #skalarni proizvod histograma(vektora)
    dot_product = reduce(lambda acc, val: acc+val, starmap(lambda x, y: x * y, zip(flat_hist1, flat_hist2)))

    #norm1 = np.linalg.norm(flat_hist1)  #duzina prvog vektora
    #norm2 = np.linalg.norm(flat_hist2)  #duzina drugog vektora
    norm1 = euclid_norm(flat_hist1)
    norm2 = euclid_norm(flat_hist2)

    #provera zbog deljenja s nulom
    if norm1 == 0 or norm2 == 0:
        #ako je jedan vektor nula, slicnost je 0
        return 0.0

    #kosinusna slicnost
    similarity = dot_product / (norm1 * norm2)
    return similarity


def plot_histograms(histograms, bins_num):
    colors = ['red', 'green', 'blue']  #boje za svaku komponentu
    labels = ['Red', 'Green', 'Blue']  #oznake za komponente

    #petlja kroz tri komponente(R, G, B)
    for i in range(3):
        plt.plot(histograms[i], color=colors[i], label=f'{labels[i]} Component')


    #plt.ylim(0, 1)  #Y-osa od 0 do 1
    plt.title('Normalized Color Histograms')
    plt.xlabel('Bins')
    plt.ylabel('Frequency')
    plt.legend()
    plt.show()


    print(f"BINS: ")
    bin_width = 256 // bins_num
    for i in range(bins_num):
        start = i * bin_width
        end = (i + 1) * bin_width
        print(f"\t Bin {i}: {start}-{end}")

    print("Normalized Histograms (RGB):")
    for i in range(3):
        print(f"\t {labels[i]} histogram:  {histograms[i]}")

#'airplane', 'automobile', 'bird', 'cat', 'deer',

def img_to_histo(cifar10_img):# RGB*32*32
    cifar10_img = cifar10_img.transpose(2, 0, 1)
    r = cifar10_img[0]

    g = cifar10_img[1]
    b = cifar10_img[2]
    #calculate_normalized_bins_histograms(r,g,b)

    histogram = calculate_normalized_bins_histograms(r,g,b)
    return histogram

def img_to_class(className, image_path):

    pass
    
def map_all_images(class_name, class_images):  #Radi samo za jednu klasu
    #akumuliraj sve slike u SUMU (pomocu reduce)
        
    histograms = map(img_to_histo, class_images)
    total_class_sum = reduce(lambda accumulate, hist: accumulate + hist, histograms, np.zeros((3, NUM_BINS), dtype=np.float32))
    total_class_sum /= len(class_images)#AVERAGE
    return class_name, total_class_sum


from functools import reduce

def classify_image(test_histogram, class_registry):
    #similarities = map(
    #lambda class_entry: (class_entry[0],cosine_similarity(test_histogram, class_entry[1])),
     #   class_registry)
    
    def calculate_similarity(class_entry):
        class_name, avg_histogram = class_entry
        return cosine_similarity(test_histogram, avg_histogram)

    #napravi (shuffle) listu slicnosti za svaku klasu
    similarities = map(calculate_similarity, class_registry)

    similarities = list(similarities)
    print("Class similarities:", similarities)

    #reduce za nalaženje najbolje klase

    def find_best_match(accumulate, current): #accumulate[0] je ime klase, accumulate[1] je slicnost
        if current[1] > accumulate[1]:
            return current
        else:
            return accumulate

    #best_match = reduce(
     #   lambda best, current: current if current[1] > best[1] else best,similarities,
      #  ("None", -1)
    #
        #bez enumerate bi morali samo da otpakujemo tuple current[0], current[1]
    best_match = reduce(find_best_match, enumerate(similarities), ("None", -1))
    

    return ("test_image", best_match[0], best_match[1])

    

#import matplotlib.pyplot as plt
if __name__ == '__main__':

    dict_cifar10_images = cifar10.load_balanced_cifar10(samples_per_class=100)

    #'airplane', 'automobile', 'bird', 'cat', 'deer',
    class_registry = [None] * 5
    class_registry[0] = map_all_images("airplane",dict_cifar10_images['airplane'])
    class_registry[1] = map_all_images("automobile",dict_cifar10_images['automobile'])
    class_registry[2] = map_all_images("bird",dict_cifar10_images['bird'])
    class_registry[3] = map_all_images("cat",dict_cifar10_images['cat'])
    class_registry[4] = map_all_images("deer",dict_cifar10_images['deer'])
    
    #test_img_path = 'miyamotoMusashi.jpeg'
    test_img_path = 'test2.png'
    test_hist = calculate_normalized_bins_histograms_withPath_(test_img_path)
    res = classify_image(test_hist, class_registry)
    print(res, "class name:", class_registry[res[1]][0])



    #plot_histograms(histograms, 256)
    #plot_histograms(histograms, 256)
    #plot_histograms(histograms, NUM_BINS)