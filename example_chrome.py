import os
import json
import platform
import asyncio
import logging
from apis.cli import run_cli
import sys
from typing import List, Optional
from dataclasses import dataclass
from rich.console import Console
from rich.live import Live
from rich.traceback import install
from apis import PlaywrightAPI

# Configure logging
logging.getLogger("playwright").setLevel(logging.CRITICAL)
logging.getLogger("asyncio").setLevel(logging.CRITICAL)
logging.getLogger("websockets").setLevel(logging.CRITICAL)
logging.basicConfig(level=logging.CRITICAL)

install()
console = Console()

# Constants
CONFIG_PATH = os.path.join(os.getcwd(), "config.json")
DEFAULT_MAX_THREADS = 3
DEFAULT_TIME_RETRY = 0
DEFAULT_SELECTED_PROFILES = []
MAX_RETRY_ATTEMPTS = 2
RETRY_DELAY = 3


@dataclass
class BrowserProfile:
    name: str
    path: str
    browser_type: str = ""  # Empty string means use default browser


class ConfigManager:
    """Manages application configuration"""

    @staticmethod
    def load_config() -> dict:
        """Load configuration from config.json"""
        if not os.path.exists(CONFIG_PATH):
            default_config = {
                "selected_profiles": DEFAULT_SELECTED_PROFILES,
                "chrome_base_path": ConfigManager.get_chrome_base_path(),
                "max_threads": DEFAULT_MAX_THREADS,
                "time_retry": DEFAULT_TIME_RETRY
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
    def get_chrome_base_path() -> str:
        """Get Chrome base path based on OS"""
        if platform.system() == "Windows":
            return os.path.join(
                os.getenv("LOCALAPPDATA"), "Google", "Chrome", "User Data"
            )
        elif platform.system() == "Darwin":
            return os.path.join(
                os.path.expanduser("~"),
                "Library",
                "Application Support",
                "Google",
                "Chrome",
            )
        else:
            return os.path.join(os.path.expanduser("~"), ".config", "google-chrome")

    @staticmethod
    def get_available_profiles() -> List[BrowserProfile]:
        """Get available Chrome profiles"""
        base_path = ConfigManager.get_chrome_base_path()
        profiles = []

        # List of system directories to exclude
        system_dirs = {
            "System Profile",
            "Guest Profile",
            "NativeMessagingHosts",
            "Safe Browsing",
            "Local Traces",
            "GrShaderCache",
            "AutofillStates",
            "TpcdMetadata",
            "PrivacySandboxAttestationsPreloaded",
            "OpenCookieDatabase",
            "Crashpad",
            "CertificateRevocation",
            "OnDeviceHeadSuggestModel",
            "FirstPartySetsPreloaded",
            "SSLErrorAssistant",
            "ShaderCache",
            "CookieReadinessList",
            "ZxcvbnData",
            "SafetyTips",
            "OriginTrials",
            "MEIPreload",
            "FileTypePolicies",
            "GraphiteDawnCache",
            "segmentation_platform",
            "component_crx_cache",
            "extensions_crx_cache",
            "RecoveryImproved",
            "AmountExtractionHeuristicRegexes",
            "Subresource Filter",
            "ProbabilisticRevealTokenRegistry",
            "WidevineCdm",
            "Crowd Deny",
            "PKIMetadata",
            "OptimizationHints",
            "TrustTokenKeyCommitments",
            "optimization_guide_model_store",
        }

        if os.path.exists(base_path):
            # Get the first available profile
            for profile_dir in os.listdir(base_path):
                profile_path = os.path.join(base_path, profile_dir)
                if os.path.isdir(profile_path) and profile_dir not in system_dirs:
                    profiles.append(BrowserProfile(name=profile_dir, path=profile_path))
                    break  # Only get the first profile
        
        # Nếu không tìm thấy profile, tạo một profile mặc định
        if not profiles:
            console.print("[bold yellow]Không tìm thấy profile Chrome, sử dụng mặc định...[/bold yellow]")
            profiles.append(BrowserProfile(name="Default", path=""))
            
        return profiles

    @staticmethod
    def get_selected_profiles() -> List[str]:
        """Get selected profiles from config"""
        config = ConfigManager.load_config()
        return config.get("selected_profiles", DEFAULT_SELECTED_PROFILES)


class BrowserManager:
    """Manages browser operations"""

    def __init__(self):
        self.status_message: str = ""
        self.status_color: str = "yellow"

    def update_status(self, message: str, color: str = "yellow") -> None:
        """Update the browser status with message and color"""
        self.status_message = message
        self.status_color = color

    # Utility methods for common status updates
    def status_info(self, message: str) -> None:
        """Set info status with yellow color"""
        self.update_status(message, "yellow")

    def status_success(self, message: str) -> None:
        """Set success status with green color"""
        self.update_status(message, "bold green")

    def status_error(self, message: str, error: Optional[Exception] = None) -> None:
        """Set error status with red color and optional error message"""
        if error:
            self.update_status(f"{message}: {str(error)}", "bold red")
        else:
            self.update_status(message, "bold red")

    def status_warning(self, message: str) -> None:
        """Set warning status with yellow color"""
        self.update_status(message, "bold yellow")

    def get_browser_options(self) -> dict:
        """Get standard browser launch options for Chrome only"""
        # Base options for Chrome browser
        options = {
            "headless": False,
            "args": [
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-software-rasterizer",
                "--password-store=basic",
                "--restore-last-session",
            ],
            "ignore_default_args": ["--enable-automation"],
            "timeout": 30000,  # 30 seconds
            "slow_mo": 50,  # Slow down actions by 50ms
            "channel": "chrome"  # Luôn sử dụng Chrome
        }
        
        console.print("[bold cyan]Sử dụng trình duyệt Chrome[/bold cyan]")
        return options

    def get_browser_type(self) -> str:
        """
        Phương thức này không còn cần thiết vì chúng ta đang sử dụng trình duyệt mặc định của hệ thống,
        nhưng giữ lại để đảm bảo khả năng tương thích với code hiện tại
        """
        return ""  # Trả về chuỗi rỗng

    async def setup_browser(self, profile_path: str = None) -> PlaywrightAPI:
        """Setup browser connection with retry mechanism"""
        for attempt in range(MAX_RETRY_ATTEMPTS):
            try:
                # Create browser instance
                browser = PlaywrightAPI(profile_path)
                
                # Set up launch options from the centralized configuration
                options = self.get_browser_options()
                
                # Không cần thiết lập browser_type vì chúng ta đang sử dụng trình duyệt hệ thống
                browser.options = options

                # Launch browser (with or without persistent context)
                await browser.launch()
                return browser
            except Exception as e:
                self.status_warning(f"Browser setup attempt {attempt+1}/{MAX_RETRY_ATTEMPTS} failed: {str(e)}")
                if attempt == MAX_RETRY_ATTEMPTS - 1:
                    self.status_error("Failed to setup browser after maximum attempts", e)
                    raise
                await asyncio.sleep(RETRY_DELAY)

    async def cleanup(self, browser: Optional[PlaywrightAPI]) -> None:
        """Cleanup browser resources with better error handling"""
        if not browser:
            return
            
        try:
            await asyncio.wait_for(browser.quit_all(), timeout=10)
        except Exception as exc:
            self.status_warning(f"Browser cleanup issue: {exc}")


class AutomationTask:
    """Handles automation tasks"""

    def __init__(self, browser_manager: BrowserManager):
        self.browser_manager = browser_manager

    async def run_browser_tasks(
        self, browser: PlaywrightAPI, profile_name: str
    ) -> None:
        """Execute browser automation tasks"""
        try:
            # Navigate to Google
            self.browser_manager.status_info("Opening Google...")
            await browser.open_url("https://www.google.com")

            # Perform search
            self.browser_manager.status_info("Performing search...")
            await browser.fill('//input[@name="q"]', "NextGen Automation")
            await browser.keyboard_press("Enter")

            # Wait for results
            self.browser_manager.status_info("Waiting for results...")
            await asyncio.sleep(5)

            self.browser_manager.status_success("Done!")
        except Exception as e:
            self.browser_manager.status_error("Error during automation", e)
            raise


class Main:
    """Main application class"""

    task_type = AutomationTask

    def __init__(self):
        self.config = ConfigManager.load_config()
        self.browser_manager = BrowserManager()
        self.automation_task = self.task_type(self.browser_manager)

    async def start(self):
        """Start the automation process"""
        await asyncio.sleep(1)
        
        # Sử dụng Chrome với profile đầu tiên
        profile = self.get_first_profile()
        
        # Initialize the Live display object for status updates
        status_text = f"[cyan]Starting automation process...[/cyan]"
        live = Live(status_text, console=console, refresh_per_second=4)
        
        console.print("[bold cyan]Đang sử dụng trình duyệt Google Chrome[/bold cyan]")

        # Update status display function
        def update_display():
            status_text = f"[{self.browser_manager.status_color}]{self.browser_manager.status_message}[/{self.browser_manager.status_color}]"
            live.update(status_text)

        # Set up a task to periodically update the display
        async def status_updater():
            while True:
                update_display()
                await asyncio.sleep(0.5)

        # Start the live display
        with live:
            status_task = asyncio.create_task(status_updater())

            try:
                await self.process_run(profile)
            except Exception as e:
                live.update(f"[red]Error during automation: {e}[/red]")
                raise
            finally:
                status_task.cancel()
                try:
                    await status_task
                except asyncio.CancelledError:
                    pass

    def get_first_profile(self) -> Optional[BrowserProfile]:
        """Get the first available Chrome profile"""
        try:
            available_profiles = ConfigManager.get_available_profiles()
            if not available_profiles:
                console.print("[bold red]No Chrome profiles found![/bold red]")
                return None

            # Get the first profile
            first_profile = available_profiles[0]
            console.print(
                f"\n[bold green]Using profile: {first_profile.name}[/bold green]"
            )
            return first_profile

        except Exception as e:
            console.print(f"[red]Error getting profile: {e}[/red]")
            return None

    async def process_run(self, profile: BrowserProfile):
        """Process a single profile run"""
        retries = max(0, int(self.config.get("time_retry", DEFAULT_TIME_RETRY)))
        for attempt in range(retries + 1):
            browser = None
            try:
                browser = await self.browser_manager.setup_browser(profile.path if profile else None)
                self.browser_manager.status_info("Connected")
                await self.automation_task.run_browser_tasks(
                    browser, profile.name if profile else "Default Browser"
                )
                return
            except Exception as exc:
                if attempt == retries:
                    raise
                self.browser_manager.status_error(f"Retry {attempt + 1}/{retries}", exc)
            finally:
                await self.browser_manager.cleanup(browser)
            await asyncio.sleep(1)


def run(app_type):
    try:
        os.system("cls" if platform.system() == "Windows" else "clear")
        

        # Load and validate configuration
        config = ConfigManager.load_config()

        # Get time_retry configuration
        if "time_retry" not in config:
            time_retry = int(
                input("\nEnter time retry if run error [0]: ")
                or str(DEFAULT_TIME_RETRY)
            )
            config["time_retry"] = time_retry
            ConfigManager.save_config(config)

        console.print("\n[bold green]Welcome to Nextgen Automation Team![/bold green]")
        console.print(
            "\n[bold green]Starting the program... (Ctrl + C onetime to stop the program)[/bold green]\n"
        )

        run_cli(app_type().start())

    except Exception as e:
        console.print(f"[red]Error app: {e}[/red]")
        sys.exit(1)
    else:
        console.print("[bold green]Run Done ![/bold green]")


if __name__ == "__main__":
    run(Main)
