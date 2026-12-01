import cv2
import os
import random
import math
from deepface import DeepFace
import mediapipe as mp
import numpy as np

mp_face_mesh = mp.solutions.face_mesh

# ==========================================
# 1. PERSIAPAN MEDIAPIPE & DEEPFACE
# ==========================================
face_mesh = mp_face_mesh.FaceMesh(
    max_num_faces=1, 
    min_detection_confidence=0.5, 
    min_tracking_confidence=0.5
)

THRESHOLD = 0.40
# Batas tekstur. Jika di bawah angka ini, dianggap layar HP / Foto Buram. 
# Sesuaikan angka ini dengan kamera laptop Anda (biasanya wajah asli > 100, HP < 80).
LAPLACIAN_THRESHOLD = 80.0 

db_path = r"C:\Users\Thinkpad X13\Documents\Coding\Projek Pengolahan Citra\database_wajah"
video_capture = cv2.VideoCapture(0)
cv2.namedWindow('Kamera Absensi', cv2.WINDOW_NORMAL)

def generate_tantangan():
    return [random.choice(["tengok_kiri", "tengok_kanan", "tengok_bawah"]) for _ in range(5)]

# FITUR BARU 1: Fungsi Auto-Correction Pencahayaan (CLAHE)
def terapkan_clahe(img):
    # Mengubah gambar ke ruang warna LAB untuk memisahkan kecerahan (L) dan warna (A, B)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    # Meratakan pencahayaan pada channel L (Kecerahan)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    cl = clahe.apply(l)
    limg = cv2.merge((cl, a, b))
    # Kembalikan ke warna asli BGR
    final = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)
    return final

# ==========================================
# 2. VARIABEL LIVENESS & STATUS
# ==========================================
gerakan_target = generate_tantangan()
gerakan_index = 0
liveness_lulus = False
tunggu_tengah = True 
siap_scan = False

recognized_name = "Belum Absen"
last_x, last_y, last_w, last_h = 0, 0, 0, 0
distance_score = 0.0

# ==========================================
# 3. LOOP UTAMA
# ==========================================
while True:
    ret, frame_asli = video_capture.read()
    if not ret: break

    h, w, _ = frame_asli.shape
    
    # Terapkan Auto-Correction pada seluruh frame kamera
    frame = terapkan_clahe(frame_asli)
    
    # KOTAK PEMBATAS (ROI)
    box_w, box_h = 300, 360  
    roi_x1 = int((w - box_w) / 2)
    roi_y1 = int((h - box_h) / 2)
    roi_x2 = roi_x1 + box_w
    roi_y2 = roi_y1 + box_h

    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    hasil = face_mesh.process(frame_rgb)
    
    box_color = (0, 255, 255)
    pesan_peringatan = ""
    skor_tekstur = 0.0

    # RULE 1: JIKA WAJAH HILANG/TERTUTUP, RESET
    if not hasil.multi_face_landmarks:
        liveness_lulus = False
        siap_scan = False
        recognized_name = "Belum Absen"
        gerakan_target = generate_tantangan()
        gerakan_index = 0
        tunggu_tengah = True 
        pesan_peringatan = "POSISIKAN WAJAH DI DALAM BINGKAI"
        box_color = (0, 0, 255)
    else:
        landmarks = hasil.multi_face_landmarks[0].landmark
        
        # Koordinat Tepi Wajah
        face_x1 = max(0, int(min([lm.x for lm in landmarks]) * w))
        face_y1 = max(0, int(min([lm.y for lm in landmarks]) * h))
        face_x2 = min(w, int(max([lm.x for lm in landmarks]) * w))
        face_y2 = min(h, int(max([lm.y for lm in landmarks]) * h))

        wajah_di_dalam_box = (
            face_x1 >= roi_x1 and face_y1 >= roi_y1 and 
            face_x2 <= roi_x2 and face_y2 <= roi_y2
        )

        if not wajah_di_dalam_box:
            liveness_lulus = False
            siap_scan = False
            recognized_name = "Belum Absen"
            gerakan_target = generate_tantangan()
            gerakan_index = 0
            tunggu_tengah = True 
            pesan_peringatan = "MASUKKAN SELURUH WAJAH KE BINGKAI!"
            box_color = (0, 0, 255)
        else:
            # FITUR BARU 2: Cek Tekstur Laplacian (Deteksi Layar HP / Video Call)
            # Potong area wajah untuk dianalisis teksturnya
            wajah_crop = frame[face_y1:face_y2, face_x1:face_x2]
            if wajah_crop.size > 0:
                gray_wajah = cv2.cvtColor(wajah_crop, cv2.COLOR_BGR2GRAY)
                skor_tekstur = cv2.Laplacian(gray_wajah, cv2.CV_64F).var()

            # Tolak jika tekstur terlalu halus/rendah (ciri-ciri layar HP / foto)
            if skor_tekstur < LAPLACIAN_THRESHOLD:
                liveness_lulus = False
                siap_scan = False
                pesan_peringatan = "TOLAK: TERDETEKSI LAYAR/FOTO PALSU!"
                box_color = (0, 0, 255)
            else:
                box_color = (0, 255, 0)
                
                # RULE 1.5: CEK MASKER & KACAMATA
                bibir_atas_y = landmarks[13].y
                bibir_bawah_y = landmarks[14].y
                jarak_bibir = abs(bibir_bawah_y - bibir_atas_y) * h
                
                mata_kiri_y = abs(landmarks[159].y - landmarks[145].y) * h
                mata_kanan_y = abs(landmarks[386].y - landmarks[374].y) * h

                if jarak_bibir < 2.5 or mata_kiri_y < 1.5 or mata_kanan_y < 1.5:
                    pesan_peringatan = "HARAP LEPAS MASKER / KACAMATA!"
                    box_color = (0, 165, 255) 
                else:
                    hidung_x, hidung_y = landmarks[1].x, landmarks[1].y
                    dahi_y = landmarks[10].y
                    dagu_y = landmarks[152].y
                    pipi_kiri_x = landmarks[234].x
                    pipi_kanan_x = landmarks[454].x

                    lebar_wajah = pipi_kanan_x - pipi_kiri_x
                    rasio_yaw = (hidung_x - pipi_kiri_x) / lebar_wajah if lebar_wajah != 0 else 0.5
                    tinggi_wajah = dagu_y - dahi_y
                    rasio_pitch = (hidung_y - dahi_y) / tinggi_wajah if tinggi_wajah != 0 else 0.4

                    is_kiri = rasio_yaw > 0.72
                    is_kanan = rasio_yaw < 0.28
                    is_bawah = rasio_pitch > 0.58 
                    is_tengah = (0.28 <= rasio_yaw <= 0.72) and (rasio_pitch <= 0.56)

                    # RULE 2: LIVENESS 5 TAHAP
                    if not liveness_lulus:
                        gerakan_aktif = gerakan_target[gerakan_index]

                        if tunggu_tengah:
                            if is_tengah:
                                tunggu_tengah = False 
                                pesan_peringatan = ""
                            else:
                                pesan_peringatan = "TATAP LAYAR LURUS KE DEPAN..."
                                box_color = (255, 255, 0) 
                        else:
                            if is_kiri or is_kanan or is_bawah:
                                if (is_kiri and gerakan_aktif == "tengok_kiri") or \
                                   (is_kanan and gerakan_aktif == "tengok_kanan") or \
                                   (is_bawah and gerakan_aktif == "tengok_bawah"):
                                    
                                    gerakan_index += 1
                                    tunggu_tengah = True 
                                    if gerakan_index >= 5:
                                        liveness_lulus = True
                                        siap_scan = False
                                else:
                                    gerakan_target = generate_tantangan()
                                    gerakan_index = 0
                                    tunggu_tengah = True 
                                    pesan_peringatan = "SALAH GERAKAN! DIULANG DARI AWAL"
                                    box_color = (0, 0, 255)

                        if not liveness_lulus and pesan_peringatan == "":
                            cv2.putText(frame, f"Tahap {gerakan_index+1}/5: {gerakan_aktif.upper()}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
                    
                    # RULE 3: SINKRONISASI DEEPFACE & CROP PRESISI
                    else:
                        if not siap_scan:
                            if is_tengah:
                                siap_scan = True
                            else:
                                pesan_peringatan = "TAHAN! KEMBALI TATAP LURUS UNTUK SCAN..."
                                box_color = (255, 255, 0)

                        if siap_scan:
                            if recognized_name == "Belum Absen":
                                cv2.putText(frame, "Memproses Wajah...", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                                cv2.imshow('Kamera Absensi', frame)
                                cv2.waitKey(1)
                                
                                try:
                                    margin_y = int((face_y2 - face_y1) * 0.2)
                                    margin_x = int((face_x2 - face_x1) * 0.2)

                                    crop_y1 = max(0, face_y1 - margin_y)
                                    crop_y2 = min(h, face_y2 + margin_y)
                                    crop_x1 = max(0, face_x1 - margin_x)
                                    crop_x2 = min(w, face_x2 + margin_x)

                                    frame_wajah_aktif = frame[crop_y1:crop_y2, crop_x1:crop_x2]

                                    dfs = DeepFace.find(
                                        img_path=frame_wajah_aktif, 
                                        db_path=db_path, 
                                        model_name="VGG-Face", 
                                        detector_backend="mtcnn", 
                                        distance_metric="cosine",
                                        enforce_detection=False
                                    )
                                    
                                    if len(dfs) > 0 and not dfs[0].empty:
                                        df = dfs[0]
                                        distance_score = float(df['distance'][0])
                                        
                                        if distance_score <= THRESHOLD:
                                            nama_file_asli = os.path.basename(df['identity'][0]).split('.')[0]
                                            recognized_name = nama_file_asli.split('_')[0]
                                            
                                            last_x = int(df['source_x'][0]) + crop_x1 if 'source_x' in df.columns else crop_x1
                                            last_y = int(df['source_y'][0]) + crop_y1 if 'source_y' in df.columns else crop_y1
                                            last_w = int(df['source_w'][0]) if 'source_w' in df.columns else (crop_x2 - crop_x1)
                                            last_h = int(df['source_h'][0]) if 'source_h' in df.columns else (crop_y2 - crop_y1)
                                        else:
                                            recognized_name = "Tidak Dikenal"
                                    else:
                                        recognized_name = "Tidak Dikenal"
                                        
                                except Exception as e:
                                    print(f"DeepFace Timeout / Error: {e}") 
                                    recognized_name = "Tidak Dikenal"

                            if recognized_name != "Tidak Dikenal" and recognized_name != "Belum Absen":
                                cv2.putText(frame, f"Absen Berhasil: {recognized_name}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
                                cv2.putText(frame, f"[Skor Jarak: {distance_score:.2f}]", (20, 85), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
                                if last_w != 0:
                                    cv2.rectangle(frame, (last_x, last_y), (last_x + last_w, last_y + last_h), (0, 255, 0), 2)
                            else:
                                cv2.putText(frame, "ORANG TIDAK TERDAFTAR", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)

    # Cetak Peringatan
    if pesan_peringatan != "":
        cv2.putText(frame, pesan_peringatan, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

    # Indikator Nilai Tekstur Laplacian untuk Kalibrasi
    if skor_tekstur > 0:
        warna_tekstur = (0, 255, 0) if skor_tekstur >= LAPLACIAN_THRESHOLD else (0, 0, 255)
        cv2.putText(frame, f"Skor Tekstur: {skor_tekstur:.1f}", (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, warna_tekstur, 2)

    # Bingkai hijau
    cv2.rectangle(frame, (roi_x1, roi_y1), (roi_x2, roi_y2), box_color, 2)
    
    cv2.imshow('Kamera Absensi', frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

video_capture.release()
cv2.destroyAllWindows()