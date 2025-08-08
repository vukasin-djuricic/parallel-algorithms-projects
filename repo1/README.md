[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/WPRRD-_H)

Zbog odredjenih biblioteka je bilo potrebno napraviti virtuelno okruzenje venv
Komanda add:
- bilo je potrebno namestiti tkinter:
brew install tcl-tk
brew install python-tk

namestanje virtual environmenta na MAC:
brew install pipx
pipx install Pillow
/opt/homebrew/bin/python3 -m pip install Pillow --break-system-packages

pipx install numpy
/opt/homebrew/bin/python3 -m pip install numpy --break-system-packages

pipx install scipy
/opt/homebrew/bin/python3 -m pip install scipy --break-system-packages

KOMANDE (sintaksa):
"add"
"list <id>"
"describe <id>"
"process <*.json>"
"exit"


Testiranje programa:
# 1. json obradjuje sliku id=0, 3.json obradjuje sliku id=1,
# ukoliko ometa ispis waiting... => Searchovati u kodu simulacija i zakomentarisati te linije koda
1) add <bilo sta>
2) process 1.json #(pravi sliku sa id 1, koja ce da se procesuira 20 sekundi (zbog sleep f-je))
3) process 3.json #(probace da obradi sliku koja jos nije nastala, pa ce waitovati dok se ne zavrsi proces 1.json)
4) delete 0 #(sacekace da se zavrsi proces koji koristi tu sliku, ima nezavrsene taskove)
5) exit #(setuje signal za gasenje i ceka da se svi procesi zavrse)
