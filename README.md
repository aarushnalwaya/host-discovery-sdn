# Host Discovery Service in SDN using Ryu Controller

## 📌 Problem Statement

This project implements a **Host Discovery Service in Software Defined Networking (SDN)** using the Ryu controller.
The system dynamically detects hosts, maintains a host database, and enables communication across a Mininet topology.

---

## ⚙️ Technologies Used

* Python
* Ryu SDN Controller
* Mininet
* Open vSwitch (OVS)
* Ubuntu (VirtualBox)


---

## 🚀 Setup & Execution

### 🔹 Step 1: Activate Environment

```bash
cd ~/host-discovery-sdn
source ~/ryu-env-39/bin/activate
```

---

### 🔹 Step 2: Start Controller (Terminal 1)

```bash
ryu-manager controller.py --ofp-tcp-listen-port 6633
```

✔ Expected:

* Switch connected logs
* Host discovery logs

Screenshot:
![Controller](screenshots/controller.png)
Screenshot:
![Controller](screenshots/controller_hosts.png)
---

### 🔹 Step 3: Run Topology (Terminal 2)

```bash
sleep 2
sudo python3 topology.py
```
Run this before stating again
```bash
sudo mn -c
```

Screenshot:
![Topology](screenshots/topology.png)
Screenshot:
![Scenario-1](screenshots/scenario-1.png)
Screenshot:
![Scenario-2](screenshots/scenario-2.png)

---

## 🧪 Test Scenarios

---

### ✅ Scenario 1: Full Connectivity (pingall)

```bash
pingall
```

✔ Expected Output:

```
Results: 0% dropped
```

📸 Screenshot:
![PingAll](screenshots/pingall.png)

---

### ✅ Scenario 2: Throughput Test (iperf)

```bash
h1 iperf -c h3
```

✔ Expected Output:

* Bandwidth in Gbits/sec

📸 Screenshot:
![Iperf](screenshots/iperf.png)

---

### ✅ Scenario 3: Flow Table Verification

```bash
ovs-ofctl -O OpenFlow13 dump-flows s1
ovs-ofctl -O OpenFlow13 dump-flows s2
```

✔ Expected:

* Flow entries displayed (no errors)

📸 Screenshot:
![s1_flow_table](screenshots/s1_flow_table.png)
![s2_flow_table](screenshots/s2_flow_table.png)

---

### ⭐ Scenario 4: Allowed vs Blocked Traffic (iptables)

#### 🔹 Step 1: Normal Ping (Allowed)

```bash
h1 ping -c 3 10.0.0.3
```

✔ Expected:

```
0% packet loss
```

📸 Screenshot:
![Allowed](screenshots/ping-success.png)

---

#### 🔹 Step 2: Block Traffic

```bash
h1 sudo iptables -A OUTPUT -d 10.0.0.3 -j DROP
h1 ping -c 3 10.0.0.3
```

✔ Expected:

```
100% packet loss
```

📸 Screenshot:
![Blocked](screenshots/ping-blocked.png)

---

#### 🔹 Step 3: Restore Traffic

```bash
h1 sudo iptables -F
h1 ping -c 3 10.0.0.3
```

✔ Expected:

```
0% packet loss
```

📸 Screenshot:
![Restored](screenshots/ping-restored.png)

---

## 📊 Expected Results Summary

| Scenario     | Result                       |
| ------------ | ---------------------------- |
| PingAll      | All hosts reachable          |
| Iperf        | High bandwidth               |
| Flow Tables  | Flow rules installed         |
| Block Test   | Traffic blocked successfully |
| Restore Test | Traffic restored             |

---

## 📸 Proof of Execution

All screenshots are included in the `screenshots/` folder:

* Controller logs
* PingAll output
* Iperf output
* Flow tables
* Allowed vs Blocked traffic

---

## 🎯 Conclusion

This project successfully demonstrates:

* Dynamic host discovery
* MAC/IP tracking
* Flow rule installation
* Network connectivity validation
* Traffic control using firewall rules

---

## 👨‍💻 Author

Aarush Nalwaya
