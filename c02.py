import argparse
import subprocess
import shutil
import os
import sys
import datetime
from urllib.parse import urlparse

# ASCII Art & Branding
BANNER = r"""
  ____ ___ ____  
 / ___/ _ \___ \ 
| |  | | | |__) |
| |__| |_| / __/ 
 \____\___/_____| v3.0 PRO
                                      
    CREATED BY CURIOUSOXYGEN
    Automated Security Scanner
"""

def print_banner():
    print(BANNER)

def check_go():
    """Checks if Go is installed."""
    return shutil.which("go") is not None

def install_tools():
    """Attempts to install missing tools."""
    print("[*] Starting Auto-Installation of required tools...")
    
    # Check Go
    if not check_go():
        print("[!] Error: 'go' (Golang) is not installed or not in PATH.")
        print("    Please install Go from https://go.dev/dl/ and try again.")
        return False

    tools_map = {
        "subfinder": "github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest",
        "amass": "github.com/owasp-amass/amass/v4/...@master",
        "httpx": "github.com/projectdiscovery/httpx/cmd/httpx@latest",
        "nuclei": "github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest"
    }

    for tool, path in tools_map.items():
        if shutil.which(tool) is None:
            print(f"[*] Installing {tool}...")
            subprocess.run(f"go install -v {path}", shell=True)
        else:
            print(f"[+] {tool} is already installed.")
        
    # Check Nmap (Hard to auto-install cross-platform via script reliably without admin, trying winget for windows)
    if shutil.which("nmap") is None:
        print("[*] Nmap not found. Attempting to install via Winget...")
        try:
            subprocess.run("winget install -e --id Insecure.Nmap", shell=True)
            print("[*] Note: You might need to restart your terminal after Nmap installation.")
        except:
            print("[!] Failed to run winget. Please install Nmap manually: https://nmap.org/download.html")
    else:
        print("[+] Nmap is already installed.")

    print("[*] Installation check finished. Please restart your terminal if you just installed new tools.")
    return True

def check_tools(auto_install=False):
    """Checks tools and optionally installs them."""
    tools = ["nmap", "subfinder", "amass", "httpx", "nuclei"]
    missing = []
    
    for tool in tools:
        if shutil.which(tool) is None:
            missing.append(tool)
    
    if missing:
        print(f"[!] Missing tools: {', '.join(missing)}")
        if auto_install:
            input("Press Enter to attempt auto-installation (requires Go and Winget)...")
            return install_tools()
        else:
            print("    Run with '--install' to attempt automatic installation.")
            return False
    return True

def get_domain(url_str):
    """Extracts domain from URL."""
    if not url_str.startswith("http"):
        url_str = "http://" + url_str
    parsed = urlparse(url_str)
    return parsed.netloc or parsed.path

def run_command(command, description, output_file=None, timeout=None):
    """Runs a shell command and streams output to console."""
    print(f"[*] Starting: {description}...")
    output_lines = []
    
    try:
        # Use Popen to stream output
        process = subprocess.Popen(
            command, 
            shell=True, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.STDOUT, # Merge stderr to see errors live
            text=True,
            bufsize=1, # Line buffered
            universal_newlines=True
        )
        
        # Read line by line
        # We use a poll loop to check for timeout manually since we are reading stdout
        import time
        start_time = time.time()
        # Default internal timeout 20 mins if not specified
        timeout_val = timeout if timeout else 1200 
             
        while True:
            output = process.stdout.readline()
            if output == '' and process.poll() is not None:
                break
            if output:
                sys.stdout.write(output)
                sys.stdout.flush()
                output_lines.append(output)
            
            # Check timeout
            if time.time() - start_time > timeout_val:
                process.kill()
                print(f"\n[!] {description} timed out after {timeout_val} seconds.")
                return "".join(output_lines)
                
        return_code = process.wait()
        
        if return_code != 0:
            print(f"[!] {description} failed.")
            return "".join(output_lines)
        
        print(f"[+] {description} completed.")
        return "".join(output_lines)
        
    except Exception as e:
        print(f"[!] Exception: {str(e)}")
        return "".join(output_lines)

def scan(args):
    target = args.target
    domain = get_domain(target)
    print(f"[*] Target: {domain}")
    
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    report_dir = "reports"
    os.makedirs(report_dir, exist_ok=True)
    report_file = os.path.join(report_dir, f"report_{domain}_{timestamp}.md")
    
    # Temp files for inter-tool communication
    subs_file = os.path.join(report_dir, f"subs_{domain}.txt")
    live_file = os.path.join(report_dir, f"live_{domain}.txt")
    
    report_content = f"# Scan Report: {domain}\n"
    report_content += f"**Created by:** c02 (curiousoxygen)\n"
    report_content += f"**Date:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    
    # 1. Subfinder
    # We output to stdout to capture for report AND write to file for next steps
    cmd_subfinder = f"subfinder -d {domain} -silent -o {subs_file}"
    subfinder_out = run_command(cmd_subfinder, "Subdomain Connect (Subfinder)")
    
    # Read subfinder output from file if stdout is empty (subfinder -o often suppresses stdout)
    if os.path.exists(subs_file):
        with open(subs_file, 'r') as f:
            subfinder_out = f.read()

    report_content += "## 1. Subfinder Results\n```text\n"
    report_content += subfinder_out if subfinder_out else "No output."
    report_content += "\n```\n\n"
    
    # 2. Amass (Passive)
    if not args.fast:
        cmd_amass = f"amass enum -d {domain} -passive"
        # Use user-specified timeout or default 20 mins (1200s)
        amass_timeout = int(args.timeout) * 60 if args.timeout else 1200
        amass_out = run_command(cmd_amass, "Amass Enumeration", timeout=amass_timeout)
        if amass_out:
            with open(subs_file, "a") as f:
                f.write(amass_out)
        
        report_content += "## 2. Amass Results\n```text\n"
        report_content += amass_out if amass_out else "No output or Timed Out."
        report_content += "\n```\n\n"
    else:
        print("[*] Skipping Amass (--fast mode enabled).")
        report_content += "## 2. Amass Results\nSkipped (--fast mode).\n\n"

    # 3. HTTPX (Live Check)
    if os.path.exists(subs_file):
        cmd_httpx = f"httpx -l {subs_file} -silent -o {live_file}"
        httpx_out = run_command(cmd_httpx, "Live Check (HTTPX)")
        
        # Read from file
        if os.path.exists(live_file):
            with open(live_file, 'r') as f:
                httpx_out = f.read()
                
        report_content += "## 3. Live Hosts (HTTPX)\n```text\n"
        report_content += httpx_out if httpx_out else "No live hosts found."
        report_content += "\n```\n\n"
    else:
        print("[!] No subdomains found to check with HTTPX.")
        report_content += "## 3. Live Hosts (HTTPX)\nSkipped (No subdomains).\n\n"

    # 4. Nuclei (Vuln Scan)
    # Using default templates. This can take time.
    if os.path.exists(live_file) and os.path.getsize(live_file) > 0:
        # -nc: no color (for log file cleanliness)
        cmd_nuclei = f"nuclei -l {live_file} -nc" 
        nuclei_out = run_command(cmd_nuclei, "Vulnerability Scan (Nuclei)")
        
        report_content += "## 4. Nuclei Scan Results\n```text\n"
        report_content += nuclei_out if nuclei_out else "No vulnerabilities found or scan failed."
        report_content += "\n```\n\n"
    else:
        print("[!] No live hosts to scan with Nuclei.")
        report_content += "## 4. Nuclei Scan Results\nSkipped (No live hosts).\n\n"
    
    # 5. Nmap
    nmap_args = "-sV -Pn"
    if args.scripts:
        nmap_args += " -sC"
        
    cmd_nmap = f"nmap {nmap_args} {domain}" 
    nmap_out = run_command(cmd_nmap, f"Nmap Scan ({nmap_args})")
    report_content += "## 5. Nmap Results (Main Domain)\n```text\n"
    report_content += nmap_out if nmap_out else "No output."
    report_content += "\n```\n\n"
    
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(report_content)
    
    # Cleanup temp files
    if not args.keep_temps:
        if os.path.exists(subs_file): os.remove(subs_file)
        if os.path.exists(live_file): os.remove(live_file)
    
    print(f"\n[+] Done! Report: {report_file}")

def main():
    print_banner()
    
    parser = argparse.ArgumentParser(description="c02 - Automated Security Scanner")
    parser.add_argument("-t", "--target", help="Target URL or Domain")
    parser.add_argument("--install", action="store_true", help="Install required tools")
    parser.add_argument("--scripts", action="store_true", help="Enable Nmap default scripts (-sC). WARNING: Noisier.")
    parser.add_argument("--fast", action="store_true", help="Fast mode: Skip Amass (Subfinder only).")
    parser.add_argument("--timeout", help="Timeout for long tasks (Amass) in minutes. Default: 20.")
    parser.add_argument("--keep-temps", action="store_true", help="Keep temporary files (subs.txt, live.txt)")
    
    args = parser.parse_args()
    
    if args.install:
        install_tools()
        sys.exit(0)
        
    if not args.target:
        if not check_tools(auto_install=False):
            sys.exit(1)
        parser.print_help()
        sys.exit(1)
        
    if not check_tools(auto_install=False):
        print("\n[!] Tools missing. Run with --install to fix.")
        sys.exit(1)
        
    # Pass args to scan to access flags
    scan(args)

if __name__ == "__main__":
    main()
