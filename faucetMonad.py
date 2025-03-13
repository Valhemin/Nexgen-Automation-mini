import os
import asyncio
import json
import sys
import platform
import signal
import logging
import time
import traceback
from rich.console import Console
from rich.live import Live
from rich.traceback import install
from apis import GPMLoginAPI, PlaywrightAPI

# Turn off logging for Playwright and asyncio
logging.getLogger("playwright").setLevel(logging.CRITICAL)
logging.getLogger("asyncio").setLevel(logging.CRITICAL)
logging.getLogger("websockets").setLevel(logging.CRITICAL)
logging.basicConfig(level=logging.CRITICAL)

install()
console = Console()

# Định nghĩa đường dẫn cấu hình
config_path = os.path.join(os.getcwd(), "config.json")
profiles_run_path = os.path.join(os.getcwd(), "profiles_run.txt")

mode = 'Debug' # Debug or Release

class Main:
    def __init__(self, max_threads: int, is_run_hide_ui: bool):
        # Load profiles and config at initialization
        with open(profiles_run_path, "r", encoding="utf-8") as file:
            self.profiles_to_run = [line.strip() for line in file if line.strip()]

        with open(config_path, "r", encoding="utf-8") as file:
            self.config = json.load(file)

        self.max_workers = max_threads
        self.semaphore = asyncio.Semaphore(max_threads)
        self.gpm_api = GPMLoginAPI(
            apiUrl=self.config.get("apiUrl"), runHideUi=is_run_hide_ui
        )
        self.status = {}
        self.window_configurations = {}
        
        
        
        
        
        

    # Only edit this function
    async def _run_browser_tasks(self, browser: PlaywrightAPI, profile_name):
        address = '0xd07AC867decF12A5C9dEFFf37B3c759467865c59'
        self.status[profile_name] = ("Go to monad...", "yellow")
        # await browser.open_url(url="https://bot.sannysoft.com/")
        await browser.open_url(url="https://testnet.monad.xyz/")
        
        self.status[profile_name] = ("Waiting load done...", "yellow")
        while True:
            register = await browser.element_exists("//button[text()='Register and Play for free']")
            if register:
                break
            await browser.sleep(1)
        
        self.status[profile_name] = ("Register with google", "yellow")
        await browser.click("//button[text()='Register and Play for free']")
        await browser.click("//button[text()='Google']")
        
        self.status[profile_name] = ("Wait checking...", "yellow")
        while True:
            checking = await browser.element_exists("//p[text()='Checking that you are a human...']")
            if checking:
                await browser.sleep(1)
            else:
                break
            
        self.status[profile_name] = ("Wait retry...", "yellow")
        while True:
            retry = await browser.element_exists("//button[text()='Retry']")   
            if retry:
                await browser.click("//button[text()='Retry']")
                while True:
                    self.status[profile_name] = ("Wait checking...", "yellow")
                    checking = await browser.element_exists("//p[text()='Checking that you are a human...']")
                    if checking:
                        await browser.sleep(1)
                    else:
                        break
            else:
                break 
        await browser.wait_for_selector("//h3[text()='Success!']", timeout=30000)
        await browser.click("//button[text()='Continue']")
        
        continueElement = await browser.element_exists("//button[text()='Continue']")
        if continueElement:
            await browser.click("//button[text()='Continue']") 
        
        self.status[profile_name] = ("Enter mail...", "yellow")
        await browser.type('//input[@aria-label="Email or phone"]', 'khunhac147@gmail.com')
        await browser.sleep(2)
        await browser.click("//span[text()='Next']")
        self.status[profile_name] = ("Enter password...", "yellow")
        await browser.type('//input[@aria-label="Enter your password"]', 'hailata111')
        await browser.click("//span[text()='Next']")
        await browser.click('//input[@type="submit"]')
        await browser.click("//span[text()='Continue']")
        
        self.status[profile_name] = ("Reload page...", "yellow")
        await browser.wait_for_selector("//h1[text()='GMonad']", timeout=90000)
        await browser.reload()
        await browser.wait_for_selector("//h1[text()='GMonad']", timeout=90000)
        await browser.click('#sidebar > div.flex.flex-col.h-full > div.relative.h-fit.flex.items-center.mt-auto.mb-\\[90px\\].w-full > a > div > div.relative.flex.gap-x-2.md\\:gap-x-3.items-center.text-sm.hover\\:underline > div > h2 > span')
        await browser.click("//button[text()='Settings']")
        await browser.click("//button[text()='Export Wallet']")
        await browser.click("//button[text()='Export asdo2p21']")
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        

    async def start(self):
        with console.status("[bold green]Starting...", spinner="dots") as status:
            await asyncio.sleep(1)
            self.profiles_to_run = self.get_profiles()

            if not self.profiles_to_run:
                console.print("[red]There are no profiles to run![/red]")
                return

            window_config = self.gpm_api.calculate_window_layout(
                profiles_selected=self.profiles_to_run, max_workers=self.max_workers
            )
            self.window_configurations = {
                config["id"]: config for config in window_config
            }

        with Live(console=console, refresh_per_second=10) as live:
            try:
                tasks = []
                self.live = live
                ui_task = asyncio.create_task(self.update_ui())

                for profile in self.profiles_to_run:
                    if len(tasks) >= self.max_workers:
                        done, pending = await asyncio.wait(
                            tasks, return_when=asyncio.FIRST_COMPLETED
                        )
                        tasks = list(pending)

                    async with self.semaphore:
                        task = asyncio.create_task(self.process_run(profile))
                        tasks.append(task)

                await asyncio.gather(*tasks, return_exceptions=True)
                ui_task.cancel()

            except asyncio.CancelledError:
                pass
            finally:
                if hasattr(self, "live"):
                    self.live.update(self.render_status())
                await asyncio.sleep(1)
                self.live.stop()
                ui_task.cancel()

    async def process_run(self, profile):
        profile_id = profile.get("id")
        profile_name = profile.get("name")
        browser = None
        retries = 0
        
        window_config = self.window_configurations.get(profile_id)
        remote_debug = await self._start_browser_with_retry(
            profile_id, window_config
        )
        
        self.status[profile_name] = (remote_debug, "yellow")
        if not remote_debug:
            raise Exception("Failed to start browser after retry")

        self.status[profile_name] = ("Connecting...", "yellow")
        browser = await self._setup_browser(remote_debug)
        self.status[profile_name] = ("Connected", "yellow")
        
        try:
            while retries <= config["time_retry"]:
                try:
                    if retries > 0:
                        self.status[profile_name] = (f"Retrying...", "yellow")
                    await self._run_browser_tasks(browser, profile_name)
                    break  # Thoát khỏi vòng lặp nếu thành công

                except asyncio.CancelledError:
                    self.status[profile_name] = ("Stopping...", "bold yellow")
                    break
                except Exception as e:
                    self.status[profile_name] = (f"Error: {e}", "bold yellow")
                    
                    if mode == 'Debug':
                        self.status[profile_name] = (f"\nDebug mode - Error: {str(e)}\n{traceback.print_exc()}", "bold red")
                        for _ in range(1800):  # Check for exit flag every 0.1 seconds for 50 seconds
                            if exit_flag:
                                break
                            await asyncio.sleep(1)
                    else:
                        retries += 1
                        self.status[profile_name] = (f"Error: {str(e)} (Retry {retries}/{config['time_retry']})", "bold red")
                        if retries > config["time_retry"]:
                            self.status[profile_name] = (f"Error: {str(e)} (Max retries reached)", "bold red")
                            break
                        await asyncio.sleep(1)  # Chờ một chút trước khi thử lại

        finally:
            await self._cleanup(browser, profile_id)

    async def _start_browser_with_retry(self, profile_id, window_config):
        for _ in range(2):  # Try twice
            remote_debug = self.gpm_api.start(
                profileId=profile_id,
                isOneProfile=len(self.profiles_to_run) == 1,
                winPos=window_config.get("winPos"),
                winScale=window_config.get("winScale"),
                winSize=window_config.get("winSize"),
            )
            if remote_debug:
                return remote_debug
            await asyncio.sleep(3)
        return None

    async def _setup_browser(self, remote_debug):
        browser = PlaywrightAPI(remote_debug)
        await browser.sleep(1)
        await browser.connect()
        return browser

    async def _cleanup(self, browser: PlaywrightAPI, profile_id):
        if browser:
            await browser.quit_all()
        await asyncio.sleep(1)
        self.gpm_api.stop(profileId=profile_id)
        await asyncio.sleep(1)

    def get_profiles(self):
        try:
            list_profiles = self.gpm_api.get_profiles()
            if not list_profiles:
                console.print("[bold red]No profiles found in GPM Login![/bold red]")
                return []

            return [
                profile
                for profile in list_profiles
                if profile.get("name", "").strip().lower()
                in [p.strip().lower() for p in self.profiles_to_run]
            ]
        except Exception as e:
            console.print(f"[red]Error get profile: {e}[/red]")
            return []

    async def update_ui(self):
        while True:
            self.live.update(self.render_status())
            await asyncio.sleep(1)

    def render_status(self):
        return "\n".join(
            f"[{color}]{profile}: {status}[/{color}]"
            for profile, (status, color) in self.status.items()
        )


exit_flag = False

async def handle_exit():
    global exit_flag
    if exit_flag:
        return

    exit_flag = True  # Đánh dấu đã nhấn thoát
    console.print("\n[bold yellow]The program is paused...[/bold yellow]")

    await asyncio.sleep(1)  # Giữ chờ để in đúng thứ tự

    console.print("[bold red]Stopping all browsers...[/bold red]\n")

    # Đóng tất cả Playwright và task
    tasks = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    for task in tasks:
        task.cancel()

    await asyncio.gather(*tasks, return_exceptions=True)  # Chờ tất cả task hủy
    await asyncio.sleep(0.5)

    console.print("\n[bold green]Exit successfully.[/bold green]")
    os._exit(0)


async def main_wrapper():
    main = Main(max_threads, is_hide_ui)
    await main.start()

if __name__ == "__main__":
    try:
        os.system("cls" if platform.system() == "Windows" else "clear")
        
        def signal_handler(signum, frame):
            asyncio.create_task(handle_exit())

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        if (
            not os.path.exists(profiles_run_path)
            or os.path.getsize(profiles_run_path) == 0
        ):
            console.print("[bold red]profiles_run.txt is empty or does not exist![/bold red]")
            os._exit(0)

        if not os.path.exists(config_path):
            default_config = {"apiUrl": "http://127.0.0.1:19995"}
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            with open(config_path, "w", encoding="utf-8") as file:
                json.dump(default_config, file, ensure_ascii=False, indent=4)

        with open(config_path, "r", encoding="utf-8") as file:
            config = json.load(file)

        # Check if max_threads exists in config
        if "max_threads" not in config:
            max_threads = int(input("\nEnter max threads [10]: ") or "10")
            config["max_threads"] = max_threads
            with open(config_path, "w", encoding="utf-8") as file:
                json.dump(config, file, ensure_ascii=False, indent=4)
        else:
            max_threads = config["max_threads"]
        
        # Add input time retry if error
        if "time_retry" not in config:
            time_retry = int(input("\nEnter time retry if run error [0]: ") or "0")
            config["time_retry"] = time_retry
            with open(config_path, "w", encoding="utf-8") as file:
                json.dump(config, file, ensure_ascii=False, indent=4)
        else:
            time_retry = config["time_retry"]

        is_hide_ui = (
            input("\nRuns the UI in the background? (y/N): ").strip().lower() == "y"
        )
        
        console.print(
            "\nConfiguration:\n"
            f"[bold]Max threads[/bold]: {max_threads}\n"
            f"[bold]Time retry[/bold]: {time_retry}\n"
            f"[bold]Run UI in the background[/bold]: {is_hide_ui}\n"
            f"To update the config, please edit the file config.json\n"
        )

        time.sleep(3)
        os.system("cls" if platform.system() == "Windows" else "clear")
        time.sleep(1)
        
        console.print("\n[bold green]Welcome to Nextgen Automation Team![/bold green]")
        console.print("\n[bold green]Starting the program... (Ctrl + C onetime to stop the program)[/bold green]\n")

        asyncio.run(main_wrapper())

    except Exception as e:
        console.print(f"[red]Error app: {e}[/red]")
        sys.exit(1)
    finally:
        console.print("\n[bold green]Run Done ![/bold green]\n")
        os._exit(0)