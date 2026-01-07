# c02 v3.0 PRO
Automated Security Scanner by curiousoxygen

## Introduction
**c02 v3.0 PRO** is a high-performance security scanner by **curiousoxygen**. It automates Subfinder, Amass, HTTPX, Nuclei, and Nmap for rapid bug bounty recon. Effortlessly discover subdomains, live hosts, and vulnerabilities with smart controls like intelligent timeouts. Transform raw targets into detailed security reports in minutes.


## Installation
Ensure you have Python, Go, and Nmap installed.
```powershell
python c02.py --install
```

## Basic Commands
Run a standard scan on a target domain:
```powershell
python c02.py -t example.com
```

Fast mode (Subfinder only, skips Amass):
```powershell
python c02.py -t example.com --fast
```

Enable Nmap default scripts (Noisier):
```powershell
python c02.py -t example.com --scripts
```

## Command with Time (Timeout)
Control how long long-running tasks (like Amass) should run. The following command sets a **10-minute timeout**:
```powershell
python c02.py -t example.com --timeout 10
```

## Credits
Created by **curiousoxygen**
