# SMART SCHOOL CROSSING MANAGEMENT (SSCM)
### AI Vision-Based Pedestrian Crossing Safety Management System

<p align="center">
  <strong>An Intelligent Pedestrian Crossing Management System Using AI Vision, PLC Automation and IoT Monitoring</strong>
</p>

<p align="center">
 <img width="1536" height="1024" alt="image" src="https://github.com/user-attachments/assets/b79a01c2-50d1-44a2-8287-8cacdc453dec" />

</p>

<p align="center">
  <img src="https://img.shields.io/badge/Project-Final%20Year%20Project-blue">
  <img src="https://img.shields.io/badge/Platform-Raspberry%20Pi-red">
  <img src="https://img.shields.io/badge/Controller-Omron%20CP1H-orange">
  <img src="https://img.shields.io/badge/Technology-AI%20Vision-green">
  <img src="https://img.shields.io/badge/Monitoring-Node--RED-purple">
  <img src="https://img.shields.io/badge/Status-Prototype-success">
</p>

---

# 1. Project Overview | Pengenalan Projek

## English

**Smart School Crossing Management (SSCM)** is an intelligent pedestrian crossing management system developed to improve pedestrian safety, particularly in school crossing environments.

The system integrates Artificial Intelligence (AI) vision technology, Raspberry Pi 4, Programmable Logic Controller (PLC), and Internet of Things (IoT) monitoring to provide a more systematic and automated pedestrian crossing operation.

SSCM uses a camera to detect pedestrian hand gestures, particularly an open-palm gesture, as a request to activate the pedestrian crossing sequence.

Once a valid gesture is detected, the Raspberry Pi processes the visual input and sends a control signal to the PLC. The PLC then manages the traffic light sequence to ensure that vehicles stop safely before pedestrians are allowed to cross.

The system also incorporates MQTT communication and a Node-RED dashboard for real-time monitoring and system diagnostics.

## Bahasa Melayu

**Smart School Crossing Management (SSCM)** merupakan sebuah sistem pengurusan lintasan pejalan kaki pintar yang dibangunkan bagi meningkatkan tahap keselamatan pengguna jalan raya, khususnya di kawasan lintasan sekolah.

Sistem ini menggabungkan teknologi penglihatan kecerdasan buatan (AI Vision), Raspberry Pi 4, Pengawal Logik Boleh Atur Cara (PLC) dan pemantauan Internet of Things (IoT) bagi menghasilkan operasi lintasan pejalan kaki yang lebih sistematik dan automatik.

SSCM menggunakan kamera untuk mengesan isyarat tangan pejalan kaki, khususnya isyarat tapak tangan terbuka sebagai permintaan untuk mengaktifkan sistem lintasan.

Apabila isyarat tangan yang sah dikesan, Raspberry Pi akan memproses input visual dan menghantar isyarat kawalan kepada PLC. Seterusnya, PLC mengawal turutan lampu isyarat bagi memastikan kenderaan berhenti dengan selamat sebelum pejalan kaki dibenarkan melintas.

Sistem ini turut dilengkapi komunikasi MQTT dan papan pemuka Node-RED untuk pemantauan masa nyata serta diagnosis sistem.

---

# 2. Project Objectives | Objektif Projek

The main objectives of SSCM are:

1. To develop an AI vision-based pedestrian gesture recognition system.
2. To implement an automated traffic light control sequence using a PLC.
3. To integrate Raspberry Pi and PLC for intelligent system operation.
4. To establish MQTT communication for data transmission and system monitoring.
5. To develop a Node-RED dashboard for real-time monitoring and diagnostics.
6. To improve the efficiency and safety of pedestrian crossing management.

**Objektif utama projek SSCM:**

1. Membangunkan sistem pengecaman isyarat tangan pejalan kaki berasaskan AI Vision.
2. Melaksanakan turutan kawalan lampu isyarat secara automatik menggunakan PLC.
3. Mengintegrasikan Raspberry Pi dan PLC bagi menghasilkan operasi sistem pintar.
4. Mewujudkan komunikasi MQTT untuk penghantaran data dan pemantauan sistem.
5. Membangunkan papan pemuka Node-RED bagi pemantauan dan diagnosis masa nyata.
6. Meningkatkan kecekapan serta keselamatan pengurusan lintasan pejalan kaki.

---

# 3. System Architecture | Seni Bina Sistem

SSCM consists of several interconnected subsystems.

### Main System Architecture

```text
          PEDESTRIAN
               |
               v
        USB WEBCAM
               |
               v
       RASPBERRY PI 4
       AI VISION SYSTEM
       HAND GESTURE
        RECOGNITION
               |
               v
         GPIO OUTPUT
               |
               v
          PLC INPUT
        OMRON CP1H
               |
               v
       PLC LADDER LOGIC
               |
       +-------+-------+
       |               |
       v               v
 TRAFFIC LIGHTS   PEDESTRIAN LIGHTS
       |
       v
   MQTT COMMUNICATION
       |
       v
      NODE-RED
       |
       v
   SYSTEM DASHBOARD
```

### System Operation | Operasi Sistem

1. The webcam captures the pedestrian's hand gesture.
2. Raspberry Pi processes the image using the gesture recognition program.
3. The system verifies the open-palm gesture based on the programmed detection conditions.
4. A valid gesture triggers a GPIO output signal.
5. The PLC receives the signal and executes the programmed ladder logic.
6. The vehicle traffic light changes according to the programmed sequence.
7. The pedestrian signal is activated for the designated crossing duration.
8. MQTT transmits relevant system information to the Node-RED dashboard.

**Nota:** Sistem menggunakan pengecaman isyarat tangan sebagai input permintaan lintasan dan bukan pengesanan kenderaan menggunakan kamera.

---

# 4. Hardware Components | Komponen Perkakasan

| No. | Hardware | Function |
|---|---|---|
| 1 | Raspberry Pi 4 Model B (4GB) | Main processing unit |
| 2 | USB Webcam | Captures pedestrian hand gestures |
| 3 | Omron CP1H PLC | Main automation controller |
| 4 | 24V DC Power Supply | Industrial control power |
| 5 | 10 Omron 8-Pin Relays | Electrical switching and interfacing |
| 6 | Vehicle Traffic Lights | Vehicle traffic indication |
| 7 | Pedestrian Traffic Lights | Pedestrian crossing indication |
| 8 | Push Buttons | Manual control and operation |
| 9 | MCB / RCCB | Electrical protection |
| 10 | Enclosure and DIN Rail | Component mounting and protection |

### Additional Components

- Electrical wiring and terminal connections
- Indicator LEDs
- Control switches
- Cable trunking
- Project enclosure
- Mounting structures

---

# 5. Software and Technologies | Perisian dan Teknologi

| Software / Technology | Application |
|---|---|
| Raspberry Pi OS | Operating system |
| Python | AI vision and system programming |
| OpenCV | Image processing |
| MediaPipe | Hand landmark detection |
| GPIO | Raspberry Pi hardware interfacing |
| CX-Programmer | PLC ladder logic programming |
| MQTT | Communication protocol |
| HiveMQ | MQTT broker |
| Node-RED | IoT integration and dashboard |
| Tkinter | Local Human-Machine Interface (HMI) |
| Linux Terminal | System configuration and deployment |

---

# 6. Main Features | Ciri-ciri Utama

### 6.1 AI Hand Gesture Recognition

**English:**  
The system uses computer vision technology to recognise pedestrian hand gestures. An open-palm gesture is used as a request to activate the pedestrian crossing system.

**Bahasa Melayu:**  
Sistem menggunakan teknologi penglihatan komputer untuk mengenal pasti isyarat tangan pejalan kaki. Isyarat tapak tangan terbuka digunakan sebagai permintaan untuk mengaktifkan sistem lintasan.

### 6.2 Automated PLC Traffic Control

**English:**  
The Omron CP1H PLC controls the traffic light sequence through programmed ladder logic.

**Bahasa Melayu:**  
PLC Omron CP1H mengawal turutan operasi lampu isyarat melalui pengaturcaraan Ladder Logic.

### 6.3 MQTT Communication

**English:**  
MQTT provides communication between the system components and monitoring platform.

**Bahasa Melayu:**  
MQTT menyediakan komunikasi antara komponen sistem dengan platform pemantauan.

### 6.4 Node-RED Dashboard

**English:**  
The Node-RED dashboard provides a monitoring interface for system status, input/output information, event records and diagnostics.

**Bahasa Melayu:**  
Papan pemuka Node-RED menyediakan antara muka pemantauan untuk status sistem, maklumat input/output, rekod peristiwa dan diagnosis.

### 6.5 Local HMI

**English:**  
A local Human-Machine Interface (HMI) provides system information and operational feedback.

**Bahasa Melayu:**  
Antara muka HMI tempatan menyediakan maklumat sistem serta maklum balas operasi kepada pengguna.

---

# 7. Traffic Light Operating Sequence | Turutan Operasi Lampu Isyarat

The system operates according to a programmed sequence.

| Stage | Vehicle Light | Pedestrian Light | Duration |
|---|---|---|---|
| 1 | Green | Red | Normal operation |
| 2 | Yellow | Red | 3 seconds |
| 3 | Red | Red | Transition |
| 4 | Red | Green | 10–15 seconds |
| 5 | Red | Green flashing | Near end of crossing |
| 6 | Green | Red | Return to normal |

**Operating Principle:**

- A valid pedestrian gesture initiates a crossing request.
- The PLC controls the vehicle traffic light transition.
- Vehicles are given a stopping period before pedestrian activation.
- Pedestrians receive a designated crossing period.
- The system returns to normal vehicle traffic operation after the crossing sequence.

---

# 8. System Workflow | Aliran Kerja Sistem

```text
START
  |
  v
Initialize Raspberry Pi
  |
  v
Initialize Camera and AI System
  |
  v
Detect Hand Gesture
  |
  v
Is Open Palm Detected?
  |
  +---- NO ----> Continue Detection
  |
  YES
  |
  v
Verify Gesture Stability
  |
  v
Send GPIO Signal
  |
  v
PLC Receives Request
  |
  v
Execute Traffic Light Sequence
  |
  v
Activate Pedestrian Crossing
  |
  v
Publish System Data via MQTT
  |
  v
Update Node-RED Dashboard
  |
  v
Return to Normal Operation
```

---

# 9. Installation and Configuration | Pemasangan dan Konfigurasi

### Hardware Setup

1. Prepare the Raspberry Pi 4 and USB webcam.
2. Connect the Raspberry Pi GPIO output to the appropriate PLC input interface.
3. Configure the Omron CP1H PLC input/output wiring.
4. Connect the traffic lights through the appropriate relay interfaces.
5. Verify the power supply and electrical protection.
6. Inspect all wiring connections before powering up the system.

### Software Setup

**Raspberry Pi**

1. Install Raspberry Pi OS.
2. Configure the Python environment.
3. Install the required Python libraries.
4. Configure the camera and GPIO interface.
5. Deploy the SSCM AI vision program.

**PLC**

1. Install CX-Programmer.
2. Configure the Omron CP1H PLC.
3. Upload the SSCM ladder logic.
4. Verify all input/output addresses.
5. Test the traffic light sequence.

**MQTT and Node-RED**

1. Configure the MQTT broker using HiveMQ.
2. Configure the MQTT connection.
3. Import the SSCM Node-RED flow.
4. Configure the relevant MQTT topics.
5. Access the dashboard through the configured network address.

---

# 10. MQTT Communication | Komunikasi MQTT

SSCM uses MQTT to transmit system information between the Raspberry Pi, MQTT broker and Node-RED dashboard.

### MQTT Topics

| Topic | Description |
|---|---|
| `sscm/data` | System data transmission |
| `sscm/event` | Event and operation records |
| `sscm/status` | System status monitoring |

### Communication Architecture

```text
RASPBERRY PI
     |
     v
 MQTT PUBLISH
     |
     v
  HIVEMQ BROKER
     |
     v
 NODE-RED MQTT SUBSCRIBE
     |
     v
 SSCM DASHBOARD
```

---

# 11. Dashboard and Monitoring | Papan Pemuka dan Pemantauan

The SSCM monitoring dashboard is developed using Node-RED.

The dashboard provides:

- System operating status
- PLC input/output monitoring
- Pedestrian crossing event records
- System diagnostics
- Operational counters
- Alarm and event information

The dashboard is designed to provide a centralised monitoring interface for observing system performance and operational conditions.

---

# 12. Testing and Validation | Pengujian dan Pengesahan

The SSCM prototype is evaluated through several functional tests.

| No. | Test | Expected Result |
|---|---|---|
| 1 | Open-palm gesture detection | Valid crossing request detected |
| 2 | Fist gesture detection | No crossing request generated |
| 3 | Raspberry Pi GPIO output | Correct control signal transmitted |
| 4 | PLC input detection | PLC receives crossing request |
| 5 | Traffic light sequence | Correct programmed sequence executed |
| 6 | MQTT communication | System information transmitted |
| 7 | Node-RED dashboard | System status displayed |
| 8 | System operation | Integrated subsystems operate together |

**Important:** Actual test results and performance measurements should be documented separately using the experimental data collected during project validation.

---

# 13. Project Limitations | Batasan Projek

The current SSCM prototype has several limitations:

1. Hand gesture recognition performance may be affected by lighting conditions.
2. Camera positioning and viewing angle influence gesture detection.
3. The system depends on the Raspberry Pi and camera operating correctly.
4. MQTT monitoring requires a functioning network connection.
5. The prototype is designed for controlled demonstration and requires further field testing before real-world deployment.
6. Hand gesture recognition may not be suitable for every pedestrian, including individuals who cannot perform the required gesture.

---

# 14. Future Improvements | Cadangan Penambahbaikan

Potential future developments include:

- Improved AI hand gesture recognition accuracy.
- Additional pedestrian input methods.
- Enhanced accessibility for users with disabilities.
- Improved environmental lighting compensation.
- Remote system monitoring and notifications.
- Advanced fault detection and alarm management.
- Industrial-grade enclosure and weather protection.
- Extended testing in actual school crossing environments.

---

# 15. Repository Structure | Struktur Repository

Suggested GitHub repository structure:

```text
SSCM/
│
├── README.md
│
├── images/
│   ├── sscm-logo.png
│   ├── sscm-prototype.jpg
│   ├── system-architecture.png
│   ├── block-diagram.png
│   └── dashboard-preview.png
│
├── raspberry-pi/
│   ├── main.py
│   ├── gesture_recognition.py
│   ├── gpio_control.py
│   └── requirements.txt
│
├── plc/
│   ├── ladder-logic/
│   └── plc-documentation/
│
├── mqtt/
│   └── mqtt-configuration.md
│
├── node-red/
│   ├── flows.json
│   └── dashboard/
│
├── documentation/
│   ├── system-design/
│   ├── testing/
│   └── user-manual/
│
└── LICENSE
```

*Note: This is a suggested repository structure. Modify it according to the actual files included in your GitHub repository.*

---

# 16. Project Gallery | Galeri Projek

### SSCM Prototype

<img width="375" height="666" alt="ca4bce38-b47d-4203-a4cd-4c697b780839-removebg-preview" src="https://github.com/user-attachments/assets/ba243a91-e16d-499a-acb3-96b53c6dafe4" />

### System Architecture

<img width="1787" height="803" alt="image" src="https://github.com/user-attachments/assets/efcec98f-fef3-4d92-8b9b-10561f4eed29" />



### Node-RED Dashboard

<img width="855" height="452" alt="image" src="https://github.com/user-attachments/assets/89744670-147e-4b2e-86d3-6f681695938a" />


---

# 17. Project Information | Maklumat Projek

| Item | Details |
|---|---|
| Project Name | Smart School Crossing Management (SSCM) |
| Project Category | Mechatronics Engineering |
| Project Type | Final Year Project |
| Institution | ADTEC Kulim |
| Main Controller | Omron CP1H PLC |
| Processing Unit | Raspberry Pi 4 Model B |
| Main Technology | AI Vision, PLC Automation and IoT |
| Programming | Python and PLC Ladder Logic |
| Monitoring Platform | Node-RED |
| Communication Protocol | MQTT |
| Development Status | Prototype |

### Project Developer

**Muhammad Yusman bin Mohd Yasrid**

Diploma in Mechatronics Engineering  
ADTEC Kulim

---

# 18. Safety Disclaimer | Penafian Keselamatan

**English**

SSCM is an academic engineering prototype developed for educational, research and demonstration purposes. It is not certified for direct deployment on public roads.

Actual traffic control applications require professional engineering assessment, regulatory approval, fail-safe mechanisms and compliance with applicable road traffic and electrical safety standards.

**Bahasa Melayu**

SSCM merupakan prototaip kejuruteraan akademik yang dibangunkan untuk tujuan pendidikan, penyelidikan dan demonstrasi. Sistem ini belum diperakui untuk digunakan secara langsung di jalan raya awam.

Aplikasi kawalan trafik sebenar memerlukan penilaian kejuruteraan profesional, kelulusan pihak berkuasa, mekanisme keselamatan gagal-selamat serta pematuhan terhadap piawaian keselamatan elektrik dan peraturan lalu lintas yang berkaitan.

---

# 19. Acknowledgement | Penghargaan

This project represents the integration of mechatronics engineering, industrial automation, artificial intelligence and Internet of Things technologies.

Special appreciation is extended to the lecturers, supervisors, technical personnel and individuals who contributed their knowledge, guidance and support throughout the development of the SSCM project.

Projek ini merupakan hasil integrasi bidang kejuruteraan mekatronik, automasi industri, kecerdasan buatan dan teknologi Internet of Things.

Setinggi-tinggi penghargaan diberikan kepada para pensyarah, penyelia, tenaga teknikal serta semua pihak yang telah memberikan ilmu, bimbingan dan sokongan sepanjang pembangunan projek SSCM.

---

# 20. License

This repository is intended for academic and educational purposes.

Copyright (c) 2026 Muhammad Yusman bin Mohd Yasrid.

Please contact the project developer before redistributing or using project materials for commercial purposes.

---

<p align="center">
  <strong>SMART SCHOOL CROSSING MANAGEMENT (SSCM)</strong>
  <br>
  <em>Intelligent Technology for Safer Pedestrian Crossings.</em>
  <br>
  <em>Teknologi Pintar untuk Lintasan Pejalan Kaki yang Lebih Selamat.</em>
</p>

<p align="center">
  Developed at ADTEC Kulim | 2026
</p>
