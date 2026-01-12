import getpass
import time
import os
import re
import uuid
import json
from datetime import datetime
from requests import post, get, exceptions as req_exceptions, Session, RequestException
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm

import signal
import sys

console = Console()
uid = str(uuid.uuid4())

REPORT_REASONS = [
    "Spam or Scam",
    "Bullying or Harassment",
    "Hate Speech or Symbols",
    "Violence or Threats",
    "Impersonation",
    "Self-Injury or Suicide",
    "Nudity or Sexual Activity",
    "Terrorism or Dangerous Organizations",
    "False Information",
    "Underage User",
    "Violent or Graphic Content",
    "Other Abusive Behavior"
]

AUTOMATED_REASON_IDS = {
    1: 1, 2: 7, 3: 6, 4: 5, 5: 8, 6: 2, 7: 4, 8: 9, 9: 3, 10: 10, 11: 11, 12: 12
}

PROXY_URL = None  # Set to e.g. "http://127.0.0.1:8080" or ask user for input

# --- SIMPLE SECURITY LOGIN SECTION ---
def security_login():
    """
    Security login to prevent unauthorized users or accidental leaks.
    Uses a regular password instead of a hash.
    """
    # Change this password to your desired secret for protection!
    SECURITY_PASSWORD = "letmein123"
    max_attempts = 3
    for attempt in range(max_attempts):
        code = getpass.getpass(f"Security Password [{attempt+1}/{max_attempts}]: ").strip()
        if code == SECURITY_PASSWORD:
            console.print("[green]Security login successful.[/green]\n")
            return True
        else:
            console.print("[red]Incorrect security password.[/red]")
    console.print("[bold red]Too many failed attempts. Exiting.[/bold red]")
    sys.exit(1)
# --- END SECURITY SECTION ---

def signal_handler(sig, frame):
    console.print("\n[red]Graceful shutdown! Cleaning up and exiting...[/red]")
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

def print_banner():
    console.rule("[bold blue]🐾 Klaws Enhanced Instagram Reporter 🐾")

def prompt_credentials():
    console.print(Panel("[yellow]Login Required[/yellow]\nPlease enter your Instagram credentials."))
    while True:
        username = Prompt.ask("Instagram Username (don't include @ or spaces)").strip().lstrip('@')
        if not username or " " in username or len(username) < 2:
            console.print("[red]Invalid username. Try again.[/red]")
            continue
        break
    while True:
        password = getpass.getpass("Instagram Password (input hidden): ")
        if not password or len(password) < 4:
            console.print("[red]Password too short. Try again.[/red]")
            continue
        break
    return username, password

def ask_proxy():
    use_proxy = Confirm.ask("Do you want to use a proxy for Instagram requests?")
    if use_proxy:
        proxy_url = Prompt.ask("Enter proxy URL (e.g. http://127.0.0.1:8080 or socks5://...)", default="")
        return proxy_url.strip() or None
    return None

def generate_device_id(username, password):
    return 'android-' + str(uuid.uuid5(uuid.NAMESPACE_DNS, username + password)).replace('-', '')[:16]

# --- 4s.txt INSTAGRAM LOGIN FUNCTION ---
def login_4s(username, password):
    """
    Instagram login function from 4s.txt.
    Returns (sessionid, csrftoken) on success, (None, None) on failure.
    """
    headers = {
        'User-Agent': 'Instagram 114.0.0.38.120 Android (30/3.0; 216dpi; 1080x2340; huawei/google; Nexus 6P; angler; angler; en_US)',
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "en-US",
        "X-IG-Capabilities": "3brTvw==",
        "X-IG-Connection-Type": "WIFI",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        'Host': 'i.instagram.com'
    }
    data = {
        '_uuid': str(uuid.uuid4()),
        'password': password,
        'username': username,
        'device_id': str(uuid.uuid4()),
        'from_reg': 'false',
        '_csrftoken': 'missing',
        'login_attempt_count': '0'
    }
    try:
        resp = post('https://i.instagram.com/api/v1/accounts/login/', headers=headers, data=data, allow_redirects=True)
        if 'logged_in_user' in resp.text:
            console.print("- Login Done [bold green]succ_Login[/bold green] ")
            sessionid = resp.cookies.get('sessionid')
            csrftoken = resp.cookies.get('csrftoken')
            return sessionid, csrftoken
        elif 'ip_block' in resp.text:
            console.print("- You have been [bold red]banned[/bold red] from Instagram (IP block)!")
        elif 'The password you entered is incorrect' in resp.text:
            console.print("- Please check your password!")
        elif "Please check your username and try again." in resp.text:
            console.print("- Username not found!")
        elif 'two_factor_required' in resp.text:
            console.print("- [bold orange3]Two Factor[/bold orange3] authentication required!")
        elif 'challenge_required' in resp.text:
            console.print("- [bold orange3]Secure[/bold orange3] account challenge!")
        elif 'inactive user' in resp.text:
            console.print('- This user is [bold red]banned[/bold red] from Instagram...')
        elif "We're working on it and we'll get it fixed as soon as we can." in resp.text:
            console.print("- Try again in a minute!")
        elif 'Please wait a few minutes before you try again' in resp.text:
            console.print("- Try again in a minute!")
        elif 'Bad request' in resp.text:
            console.print("- [bold red]Error[/bold red] in Instagram, try again in 15 minutes...")
        elif 'Invalid Parameters' in resp.text:
            console.print("- [bold red]Error[/bold red] Please reinstall the tool from the original source ...")
        else:
            console.print('- General [bold red]Error[/bold red] ...')
    except Exception as e:
        console.print(f"[red]Login failed: {e}[/red]")
    return None, None

def show_report_menu():
    table = Table(title="Reporting Options", show_lines=True)
    table.add_column("No.", style="cyan", width=4)
    table.add_column("Reason", style="magenta")
    for idx, reason in enumerate(REPORT_REASONS, 1):
        table.add_row(str(idx), reason)
    console.print(table)

def get_report_reason():
    while True:
        try:
            choice = int(Prompt.ask("Enter the number of your choice"))
            if 1 <= choice <= len(REPORT_REASONS):
                return choice, REPORT_REASONS[choice - 1]
            else:
                console.print("[red]Invalid selection. Please select a valid number.[/red]")
        except ValueError:
            console.print("[red]Please enter a valid number.[/red]")

def get_target_username():
    username = Prompt.ask("Enter the Instagram username to report (don't include @)").strip().lstrip('@')
    if not username:
        console.print("[red]Username cannot be empty.[/red]")
        return get_target_username()
    return username

def get_report_details():
    details = Prompt.ask("Describe the abusive behavior (be specific, required)").strip()
    if not details:
        console.print("[red]Details cannot be empty.[/red]")
        return get_report_details()
    return details

def confirm_report(your_username, target_username, reason, details, automated=True):
    table = Table(title="Report Summary", show_lines=True)
    table.add_column("Field", style="cyan")
    table.add_column("Value", style="magenta")
    table.add_row("Your Instagram", f"@{your_username}")
    table.add_row("Target Account", f"@{target_username}")
    table.add_row("Reason", reason)
    table.add_row("Details", details)
    console.print(table)
    if automated:
        return Confirm.ask("Proceed with automated Instagram reporting (API-based)?")
    else:
        return Confirm.ask("Proceed to manual reporting instructions?")

def manual_report_instructions(target_username, reason, details):
    console.print(Panel.fit(
        f"[bold]1.[/bold] Open the Instagram app or website and log in.\n"
        f"[bold]2.[/bold] Go to the profile of [blue]@{target_username}[/blue].\n"
        f"[bold]3.[/bold] Tap the three dots (⋯) in the top right corner.\n"
        f"[bold]4.[/bold] Select 'Report'.\n"
        f"[bold]5.[/bold] Choose the reason: [green]{reason}[/green].\n"
        f"[bold]6.[/bold] When asked for details, paste the following:\n\n"
        f"-----\n[italic]{details}[/italic]\n-----\n"
        f"[bold]7.[/bold] Submit the report.\n",
        title="Manual Reporting Instructions"
    ))
    console.print("[bold green]Thank you for helping keep the community safe! 🐾[/bold green]\n")

def get_instagram_session(username, password, proxy_url=None, verbose=False):
    # Use the classic 4s.txt login
    return login_4s(username, password)

def get_target_id(target, sessionid, csrftoken, verbose=False):
    headers_api = {
        "Connection": "close", "X-IG-Connection-Type": "WIFI",
        "mid": "XOSINgABAAG1IDmaral3noOozrK0rrNSbPuSbzHq", "X-IG-Capabilities": "3R4=",
        "Accept-Language": "ar-sa", "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "User-Agent": "Instagram 99.4.0 TweakPY_vv1ck (TweakPY_vv1ck)",
        "Accept-Encoding": "gzip, deflate"
    }
    data_api = {
        "signed_body": f"35a2d547d3b6ff400f713948cdffe0b789a903f86117eb6e2f3e573079b2f038.{{\"q\":\"{target}\"}}"
    }
    try:
        r2 = post('https://i.instagram.com:443/api/v1/users/lookup/', headers=headers_api, data=data_api)
        if 'No users found' in r2.text:
            web_headers = {
                'Host': 'www.instagram.com',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/110.0',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                'Accept-Language': 'ar,en-US;q=0.7,en;q=0.3',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Cookie': f'csrftoken={csrftoken}',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1',
                'TE': 'trailers'
            }
            adv_search = get(f'https://www.instagram.com/{target}', headers=web_headers)
            try:
                return re.findall('"profile_id":"(.*?)"', adv_search.text)[0]
            except IndexError:
                try:
                    return re.findall('"page_id":"profilePage_(.*?)"', adv_search.text)[0]
                except IndexError:
                    adv_search2 = get(
                        f'https://www.instagram.com/api/v1/users/web_profile_info/?username={target}',
                        headers={
                            'Host': 'www.instagram.com',
                            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/110.0',
                            'Accept': '*/*',
                            'Accept-Language': 'ar,en-US;q=0.7,en;q=0.3',
                            'Accept-Encoding': 'gzip, deflate, br',
                            'X-CSRFToken': csrftoken,
                            'X-IG-App-ID': '936619743392459',
                            'X-ASBD-ID': '198387',
                            'X-IG-WWW-Claim': 'hmac.AR3KPEPoXkWYhwtoCUKyUHK80GsE1g2PJI1uPtDlCyo4PHKn',
                            'X-Requested-With': 'XMLHttpRequest',
                            'Alt-Used': 'www.instagram.com',
                            'Connection': 'keep-alive',
                            'Referer': f'https://www.instagram.com/{target}/',
                            'Cookie':  f'sessionid={sessionid}',
                            'Sec-Fetch-Dest': 'empty',
                            'Sec-Fetch-Mode': 'cors',
                            'Sec-Fetch-Site': 'same-origin',
                            'TE': 'trailers'
                        }
                    )
                    return adv_search2.json()['data']['user']['id']
        elif '"spam":true' in r2.text:
            console.print("- Try again later!"); return None
        else:
            try:
                return str(r2.json()['user_id'])
            except Exception as e:
                if verbose:
                    console.print(f'- General [bold red]Error[/bold red] ... {e}')
                return None
    except Exception as e:
        if verbose:
            console.print(f"[red]Failed to obtain target ID: {e}[/red]")
    return None

def automated_instagram_report(target_username, reason_num, sessionid, csrftoken, verbose=False):
    target_id = get_target_id(target_username, sessionid, csrftoken, verbose=verbose)
    if not target_id:
        console.print("[red]Unable to find target account ID. Aborting automated report.[/red]")
        return
    report_id = AUTOMATED_REASON_IDS.get(reason_num, 1)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/110.0",
        "Host": "i.instagram.com",
        'cookie': f"sessionid={sessionid}",
        "X-CSRFToken": csrftoken,
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"
    }
    body = f'source_name=&reason_id={report_id}&frx_context='

    max_reports = 1
    while True:
        try:
            max_reports = int(Prompt.ask("How many report requests to send? (1-300)", default="1"))
            if 1 <= max_reports <= 300:
                break
            else:
                console.print("[red]Please enter a number from 1 to 300.[/red]")
        except Exception:
            console.print("[red]Invalid input. Please enter a number from 1 to 300.[/red]")

    sleep_timer = 1.5
    console.print(f"[yellow]Sending {max_reports} reports (with {sleep_timer}s between each).[/yellow]")

    count = 0
    for i in range(max_reports):
        try:
            r = post(f"https://i.instagram.com/users/{target_id}/flag/", headers=headers, data=body, allow_redirects=False)
            count += 1
            if r.status_code == 200:
                console.print(f"- Report Done with status code [ 200 ] (Total: {count})")
            elif r.status_code == 429:
                console.print(f"- Ban with status code [ {r.status_code} ]. Rate limited, sleeping for 60 seconds.")
                time.sleep(60)
            elif r.status_code == 500:
                console.print(f"- Target Not Found with status code [ {r.status_code} ]")
                break
            else:
                console.print(f"- Automated report submitted with status code [ {r.status_code} ] (Total: {count})")
            time.sleep(sleep_timer)
        except KeyboardInterrupt:
            console.print("[yellow]\nStopped reporting by user.[/yellow]")
            break
        except Exception as e:
            console.print(f"- Report Failed: {e}")
            break

def main_menu():
    menu_table = Table(title="Main Menu", show_lines=True)
    menu_table.add_column("No.", style="cyan", width=4)
    menu_table.add_column("Option", style="magenta")
    menu_table.add_row("1", "Make a New Report")
    menu_table.add_row("2", "Exit")
    console.print(menu_table)
    while True:
        try:
            choice = int(Prompt.ask("Enter the number of your choice"))
            if choice in [1, 2]:
                return choice
            else:
                console.print("[red]Invalid selection. Please select 1 or 2.[/red]")
        except ValueError:
            console.print("[red]Please enter a valid number.[/red]")

def reporting_loop(your_username, your_password, proxy_url, verbose):
    sessionid, csrftoken = None, None
    while True:
        choice = main_menu()
        if choice == 2:
            console.print("[bold blue]\nExiting Klaws Instagram Reporter. Goodbye! 🐾[/bold blue]")
            break
        show_report_menu()
        reason_num, reason = get_report_reason()
        target_ig = get_target_username()
        details = get_report_details()
        use_automated = Confirm.ask("Do you want to use [bold green]automated Instagram reporting[/bold green]? (Otherwise, manual reporting instructions will be shown)")
        if use_automated:
            if not sessionid or not csrftoken:
                console.print("[yellow]Logging in to Instagram API...[/yellow]")
                sessionid, csrftoken = get_instagram_session(your_username, your_password, proxy_url, verbose)
                if not sessionid or not csrftoken:
                    console.print("[red]Automated reporting unavailable due to login failure. Falling back to manual instructions.[/red]")
                    manual_report_instructions(target_ig, reason, details)
                    continue
            if confirm_report(your_username, target_ig, reason, details, automated=True):
                automated_instagram_report(target_ig, reason_num, sessionid, csrftoken, verbose)
            else:
                console.print("[yellow]Automated report cancelled.[/yellow]\n")
        else:
            if confirm_report(your_username, target_ig, reason, details, automated=False):
                manual_report_instructions(target_ig, reason, details)
            else:
                console.print("[yellow]Manual report cancelled.[/yellow]\n")

def main():
    print_banner()
    security_login()
    verbose = Confirm.ask("Enable verbose/debug mode?")
    proxy_url = ask_proxy()
    user_ig, user_pw = prompt_credentials()
    reporting_loop(user_ig, user_pw, proxy_url, verbose)

if __name__ == "__main__":
    main()