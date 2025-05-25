import os
import asyncio
import json
import sys
import platform
import signal
import logging
import time
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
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

# Constants
CONFIG_PATH = os.path.join(os.getcwd(), "config.json")
MODE = "Debug"  # Debug or Release
DEFAULT_API_URL = "http://127.0.0.1:19995"
DEFAULT_MAX_THREADS = 10
DEFAULT_TIME_RETRY = 0
DEFAULT_SELECTED_PROFILES = []
MAX_RETRY_ATTEMPTS = 2
RETRY_DELAY = 3


@dataclass
class WindowConfig:
    """Configuration for browser window layout"""

    winPos: Dict[str, int]
    winScale: float
    winSize: Dict[str, int]


class ConfigManager:
    """Manages application configuration"""

    @staticmethod
    def load_config() -> dict:
        """Load configuration from config.json"""
        if not os.path.exists(CONFIG_PATH):
            default_config = {
                "apiUrl": DEFAULT_API_URL,
                "selected_profiles": DEFAULT_SELECTED_PROFILES,
                "max_threads": DEFAULT_MAX_THREADS,
                "time_retry": DEFAULT_TIME_RETRY,
            }
            os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
            with open(CONFIG_PATH, "w", encoding="utf-8") as file:
                json.dump(default_config, file, ensure_ascii=False, indent=4)
            return default_config

        with open(CONFIG_PATH, "r", encoding="utf-8") as file:
            return json.load(file)

    @staticmethod
    def save_config(config: dict) -> None:
        """Save configuration to config.json"""
        with open(CONFIG_PATH, "w", encoding="utf-8") as file:
            json.dump(config, file, ensure_ascii=False, indent=4)

    @staticmethod
    def get_selected_profiles() -> List[str]:
        """Get selected profiles from config"""
        config = ConfigManager.load_config()
        return config.get("selected_profiles", DEFAULT_SELECTED_PROFILES)


class BrowserManager:
    """Manages browser operations"""

    def __init__(self, gpm_api: GPMLoginAPI):
        self.gpm_api = gpm_api
        self.status: Dict[str, Tuple[str, str]] = {}

    async def start_browser(
        self, profile_id: str, window_config: WindowConfig, is_one_profile: bool
    ) -> Optional[str]:
        """Start browser with retry mechanism"""
        for attempt in range(MAX_RETRY_ATTEMPTS):
            try:
                remote_debug = self.gpm_api.start(
                    profileId=profile_id,
                    isOneProfile=is_one_profile,
                    winPos=window_config.winPos,
                    winScale=window_config.winScale,
                    winSize=window_config.winSize,
                )
                if remote_debug:
                    return remote_debug
            except Exception as e:
                if attempt == MAX_RETRY_ATTEMPTS - 1:
                    console.print(
                        f"[red]Failed to start browser after {MAX_RETRY_ATTEMPTS} attempts: {e}[/red]"
                    )
                    return None
            await asyncio.sleep(RETRY_DELAY)
        return None

    async def setup_browser(self, remote_debug: str) -> PlaywrightAPI:
        """Setup browser connection"""
        browser = PlaywrightAPI(remote_debug)
        await browser.sleep(1)
        await browser.connect()
        return browser

    async def cleanup(self, browser: Optional[PlaywrightAPI], profile_id: str) -> None:
        """Cleanup browser resources"""
        try:
            if browser:
                await browser.quit_all()
        except Exception as e:
            console.print(
                f"[yellow]Warning: Error during browser cleanup: {e}[/yellow]"
            )
        finally:
            await asyncio.sleep(1)
            try:
                self.gpm_api.stop(profileId=profile_id)
            except Exception as e:
                console.print(
                    f"[yellow]Warning: Error during profile stop: {e}[/yellow]"
                )
            await asyncio.sleep(1)


class AutomationTask:
    """Handles automation tasks"""

    def __init__(self, browser_manager: BrowserManager):
        self.browser_manager = browser_manager

    async def run_browser_tasks(
        self, browser: PlaywrightAPI, profile_name: str
    ) -> None:
        """Execute browser automation tasks"""
        try:
            # Navigate to Monad
            self.browser_manager.status[profile_name] = ("Go to monad...", "yellow")
            await browser.open_url("https://testnet.monad.xyz/")

            ...
        except Exception as e:
            self.browser_manager.status[profile_name] = (
                f"Error during automation: {str(e)}",
                "bold red",
            )
            raise


class Main:
    """Main application class"""

    def __init__(self, max_threads: int, is_run_hide_ui: bool):
        self.config = ConfigManager.load_config()
        self.profiles_to_run = ConfigManager.get_selected_profiles()
        self.max_workers = max_threads
        self.semaphore = asyncio.Semaphore(max_threads)
        self.gpm_api = GPMLoginAPI(
            apiUrl=self.config.get("apiUrl"), runHideUi=is_run_hide_ui
        )
        self.browser_manager = BrowserManager(self.gpm_api)
        self.automation_task = AutomationTask(self.browser_manager)
        self.window_configurations: Dict[str, WindowConfig] = {}

    async def start(self):
        """Start the automation process"""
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
                config["id"]: WindowConfig(**config) for config in window_config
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

    async def process_run(self, profile: dict):
        """Process a single profile run"""
        profile_id = profile.get("id")
        profile_name = profile.get("name")
        browser = None
        retries = 0

        window_config = self.window_configurations.get(profile_id)
        remote_debug = await self.browser_manager.start_browser(
            profile_id, window_config, len(self.profiles_to_run) == 1
        )
        if not remote_debug:
            raise Exception("Failed to start browser after retry")

        self.browser_manager.status[profile_name] = ("Connecting...", "yellow")
        browser = await self.browser_manager.setup_browser(remote_debug)
        self.browser_manager.status[profile_name] = ("Connected", "yellow")

        try:
            while retries <= self.config.get("time_retry", DEFAULT_TIME_RETRY):
                try:
                    if retries > 0:
                        self.browser_manager.status[profile_name] = (
                            f"Retrying...",
                            "yellow",
                        )
                    await self.automation_task.run_browser_tasks(browser, profile_name)
                    break

                except asyncio.CancelledError:
                    self.browser_manager.status[profile_name] = (
                        "Stopping...",
                        "bold yellow",
                    )
                    break
                except Exception as e:
                    if MODE == "Debug":
                        self.browser_manager.status[profile_name] = (
                            f"\nDebug mode - Error: {str(e)}",
                            "bold red",
                        )
                        for _ in range(1800):
                            if exit_flag:
                                break
                            await asyncio.sleep(1)
                    else:
                        retries += 1
                        self.browser_manager.status[profile_name] = (
                            f"Error: {str(e)} (Retry {retries}/{self.config.get('time_retry', DEFAULT_TIME_RETRY)})",
                            "bold red",
                        )
                        if retries > self.config.get("time_retry", DEFAULT_TIME_RETRY):
                            self.browser_manager.status[profile_name] = (
                                f"Error: {str(e)} (Max retries reached)",
                                "bold red",
                            )
                            break
                        await asyncio.sleep(1)

        finally:
            await self.browser_manager.cleanup(browser, profile_id)

    def get_profiles(self) -> List[dict]:
        """Get profiles from GPM Login"""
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
        """Update UI status"""
        while True:
            self.live.update(self.render_status())
            await asyncio.sleep(1)

    def render_status(self) -> str:
        """Render current status"""
        return "\n".join(
            f"[{color}]{profile}: {status}[/{color}]"
            for profile, (status, color) in self.browser_manager.status.items()
        )


# Global variables
exit_flag = False


async def handle_exit():
    """Handle program exit"""
    global exit_flag
    if exit_flag:
        return

    exit_flag = True
    console.print("\n[bold yellow]The program is paused...[/bold yellow]")
    await asyncio.sleep(1)
    console.print("[bold red]Stopping all browsers...[/bold red]\n")

    tasks = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    for task in tasks:
        task.cancel()

    await asyncio.gather(*tasks, return_exceptions=True)
    await asyncio.sleep(0.5)
    console.print("\n[bold green]Exit successfully.[/bold green]")
    os._exit(0)


async def main_wrapper():
    """Main wrapper function"""
    main = Main(max_threads, is_hide_ui)
    await main.start()


if __name__ == "__main__":
    try:
        os.system("cls" if platform.system() == "Windows" else "clear")

        def signal_handler(signum, frame):
            asyncio.create_task(handle_exit())

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        # Load and validate configuration
        config = ConfigManager.load_config()

        # Get max_threads configuration
        if "max_threads" not in config:
            max_threads = int(
                input("\nEnter max threads [10]: ") or str(DEFAULT_MAX_THREADS)
            )
            config["max_threads"] = max_threads
            ConfigManager.save_config(config)
        else:
            max_threads = config["max_threads"]

        # Get time_retry configuration
        if "time_retry" not in config:
            time_retry = int(
                input("\nEnter time retry if run error [0]: ")
                or str(DEFAULT_TIME_RETRY)
            )
            config["time_retry"] = time_retry
            ConfigManager.save_config(config)

        # Get selected profiles configuration
        if "selected_profiles" not in config:
            selected_profiles = (
                input("\nEnter selected profiles (comma-separated): ")
                .strip()
                .split(",")
            )
            config["selected_profiles"] = [
                p.strip() for p in selected_profiles if p.strip()
            ]
            ConfigManager.save_config(config)

        is_hide_ui = (
            input("\nRuns the UI in the background? (y/N): ").strip().lower() == "y"
        )

        # Display configuration
        console.print(
            "\nConfiguration:\n"
            f"[bold]Max threads[/bold]: {max_threads}\n"
            f"[bold]Time retry[/bold]: {config['time_retry']}\n"
            f"[bold]Selected profiles[/bold]: {', '.join(config['selected_profiles'])}\n"
            f"[bold]Run UI in the background[/bold]: {is_hide_ui}\n"
            f"To update the config, please edit the file config.json\n"
        )

        time.sleep(3)
        os.system("cls" if platform.system() == "Windows" else "clear")
        time.sleep(1)

        console.print("\n[bold green]Welcome to Nextgen Automation Team![/bold green]")
        console.print(
            "\n[bold green]Starting the program... (Ctrl + C onetime to stop the program)[/bold green]\n"
        )

        asyncio.run(main_wrapper())

    except Exception as e:
        console.print(f"[red]Error app: {e}[/red]")
        sys.exit(1)
    finally:
        console.print("\n[bold green]Run Done ![/bold green]\n")
        os._exit(0)
