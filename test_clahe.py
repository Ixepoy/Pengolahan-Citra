import cv2

def terapkan_clahe(frame):
    # 1. Konversi citra dari ruang warna BGR ke LAB
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    
    # 2. Pisahkan kanal L (Luminance/kecerahan), A, dan B
    l, a, b = cv2.split(lab)
    
    # 3. Buat objek CLAHE dengan parameter sesuai proposal (clip limit 2.0, tile 8x8)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    
    # 4. Terapkan CLAHE hanya pada kanal L
    cl = clahe.apply(l)
    
    # 5. Gabungkan kembali kanal L yang sudah diperbaiki dengan kanal A dan B yang asli
    limg = cv2.merge((cl, a, b))
    
    # 6. Konversi kembali dari ruang warna LAB ke BGR
    frame_final = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)
    
    return frame_final

# Buka kamera webcam bawaan
cap = cv2.VideoCapture(0)

print("Tekan 'q' untuk keluar dari pengujian.")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    # Ubah ukuran frame agar tidak terlalu besar saat dijejerkan (opsional)
    frame = cv2.resize(frame, (640, 480))

    # Proses frame dengan fungsi CLAHE
    frame_clahe = terapkan_clahe(frame)

    # Tambahkan teks label pada masing-masing frame
    cv2.putText(frame, "ASLI (Tanpa CLAHE)", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    cv2.putText(frame_clahe, "DENGAN CLAHE", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

    # Jejerkan kedua frame berdampingan (kiri: asli, kanan: clahe)
    hasil_gabungan = cv2.hconcat([frame, frame_clahe])

    # Tampilkan jendela hasil
    cv2.imshow('Uji Coba Fitur CLAHE', hasil_gabungan)

    # Tekan 'q' untuk keluar
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()