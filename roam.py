import os
import json
import platform
import asyncio
import logging
import time
import signal
import sys
import random
import string
from typing import Dict, List, Optional, Tuple, Any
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
MODE = "Debug"  # Debug or Release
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
                await browser.sleep(1)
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
            # Attempt to close browser gracefully with timeout
            cleanup_task = asyncio.create_task(browser.quit_all())
            try:
                await asyncio.wait_for(cleanup_task, timeout=5.0)
            except asyncio.TimeoutError:
                self.status_warning("Browser cleanup timed out, forcing closure")
                # Let it continue, the browser will be force-closed
                
        except Exception as e:
            # Log the error but don't let it crash the program
            self.status_warning(f"Browser cleanup issue: {str(e)}")
            
            # For known connection closed errors, provide a more reassuring message
            if "Connection closed" in str(e):
                console.print(
                    "[yellow]Info: Browser connection was already closed. This is normal and can be ignored.[/yellow]"
                )
            else:
                console.print(
                    f"[yellow]Warning: Error during browser cleanup: {e}[/yellow]"
                )
            # Suppress the error to prevent it from bubbling up
            pass


class AutomationTask:
    """Handles automation tasks"""

    def __init__(self, browser_manager: BrowserManager):
        self.browser_manager = browser_manager
        self.existing_names = []
        self.wifi_added = []
        
    def generate_random_wifi_name(self):
        def random_string():
            return ''.join(random.choices(string.ascii_uppercase, k=3))

        # Giữ lại prefixes cũ
        original_prefixes = [
        "CafeSua", "BunBoHue", "Pho24", "LauDe", "BoTo", "Highlands", "TheCoffeeHouse",
        "TrungNguyen", "Gogi", "HotpotStory", "KichiKichi", "TraSua", "RoyalTea",
        "ChayGarden", "ComTam", "QuanNho", "NhaHangSen", "BiaHoi", "VuaCua", "BanhMi",
        "NemNuong", "Hutieu", "GaNuong", "TraChanh", "OChem", "NhaHang", "QuanNuong",
        "XienQue", "BanhXeo", "NongTrang", "TraDao", "LauThai", "BunCha", "MiQuang", "ComGa", "BoNe", "PhoBo",
        "FPT", "Viettel", "VNG", "Techcombank", "Vietcombank", "VPBank", "MBbank", "Shopee",
        "Lazada", "Grab", "MoMo", "Zalo", "ZaloPay", "Tiki", "VinGroup", "VinHomes", "VinMart",
        "THMilk", "Masan", "TheGioiDiDong", "DienMayXanh", "BachHoaXanh", "BeGroup", "GHTK",
        "NowFood", "TPBank", "ACB", "SeABank", "PNJ", "Yody", "Canifa", "Unilever", "Nestle", "Samsung", "LG", "Apple", "Xiaomi",
        "UrbanStation", "PhucLong", "CheeseCoffee", "TheRooftop", "Koi", "FeelingTea", "TocoToco", "DingTea"
        ]
        
        # Thêm các tên quán ăn Việt Nam
        vietnamese_food_places = [
            "QuanOc", "HuTieuNamVang", "BanhCanhCua", "ComSuon", "BunRieuCua", "BanhCuonNong", 
            "ChaoLong", "GoiCuon", "NemRan", "BanhXeoMienTay", "MienLuon", "ChaBong", "BunOc", 
            "CanhChua", "CaRiGa", "CanhKhoQua", "ThitKhoTrung", "CaKhoTo", "LauMam", "BotChien", 
            "ChenComHaNoi", "PhoThin", "BunDauMamTom", "BanhMiHeoQuay", "CheThai", "TraDuaXiem", 
            "MiXaoBo", "MiQuangEch", "BunMocHaNoi", "BunThangHaNoi", "MyYPho", "BoNeTaiChanh", 
            "LauCua", "CaPheDen", "TraThachVai", "MyKho", "BoLucLac", "CaNuongMuoiOt", "GoiNgo",
            "NuocMiaCayChem", "CheChuoi", "SuaChuaNepio", "SinhToBoDao", "NemChuaSC", "ThitChaQuay",
            "BoBitTet", "KeoBanhDua", "XoiGa", "BoBiaTraTan", "BanhCanTrung"
        ]
        
        # Thêm các tên người Việt Nam
        vietnamese_names = [
            "Thao", "Huong", "Linh", "Mai", "Hoa", "Trang", "Ngoc", "Nhung", "Lan", "Phuong", 
            "Ha", "Yen", "Anh", "Van", "Quynh", "Nga", "Tram", "Chi", "Hang", "Thuy", 
            "Tuan", "Minh", "Hoang", "Duc", "Hung", "Nam", "Thanh", "Dat", "Dung", "Quan", 
            "Hieu", "Long", "Trung", "Cuong", "Duy", "Huy", "Khoa", "Phong", "Vinh", "Son",
            "BacHo", "NhaBe", "CuChi", "GoVap", "ThuDuc", "PhuNhuan", "BinhThanh", "TanPhu",
            "QuyNhon", "DaKao", "DongDa", "HaDong", "CauGiay"
        ]
        
        # Kết hợp tất cả các prefix
        combined_prefixes = original_prefixes + vietnamese_food_places + vietnamese_names
        
        # Các băng tần không có dấu _ ở đầu
        frequency_bands = ["2.4G", "5G", "2.4G Guest", "5G Guest", "IOT", "Gaming", "Work", "Home"]
        paired_bands = ["2.4G", "5G", "2.4G Guest", "5G Guest"]
        
        # Tạo danh sách tên cho trường hợp "Lau 1" đến "Lau 5"
        lau_names = ["Thao", "Huong", "Linh", "Mai", "Hoa", "Trang", "Ngoc", "Nhung", "Lan", "Phuong", 
                     "Ha", "Yen", "Anh", "Van", "Quynh", "Nga", "Tram", "Chi", "Hang", "Thuy", 
                     "Tuan", "Minh", "Hoang", "Duc", "Hung", "Nam", "Thanh", "Dat", "Dung", "Quan"]
        
        # Tạo tên wifi
        while True:
            # Có 10% cơ hội tạo ra danh sách "Lau 1" đến "Lau 5"
            if random.random() < 0.3:
                lau_name = random.choice(lau_names)
                lau_wifi_names = []
                for i in range(1, 6):  # Tạo từ Lau 1 đến Lau 5
                    name = f"{lau_name} Lau {i}"
                    if name not in self.existing_names:
                        self.existing_names.append(name)
                        lau_wifi_names.append(name)
                    else:
                        # Nếu có tên bị trùng, bỏ qua tất cả và thử tên khác
                        lau_wifi_names = []
                        break
                
                # Nếu đã tạo đủ 5 tên không trùng
                if len(lau_wifi_names) == 5:
                    return lau_wifi_names
            
            prefix = random.choice(combined_prefixes)
            
            if random.random() < 0.3:
                name = f"{prefix}"
                if name not in self.existing_names:
                    self.existing_names.append(name)
                    return [name]  # Trả về danh sách chỉ có 1 tên
            else:
                # Sử dụng định dạng mới với băng tần
                band = random.choice(frequency_bands)
                
                # Nếu band là loại cần tạo cặp (2.4G/5G hoặc Guest)
                if band in paired_bands:
                    # Tạo tên chính
                    name = f"{prefix} {band}"
                    paired_name = None
                    
                    if name not in self.existing_names:
                        self.existing_names.append(name)
                        
                        # Tạo tên wifi ghép cặp tương ứng
                        if band == "2.4G":
                            paired_name = f"{prefix} 5G"
                        elif band == "5G":
                            paired_name = f"{prefix} 2.4G"
                        elif band == "2.4G Guest":
                            paired_name = f"{prefix} 5G Guest"
                        elif band == "5G Guest":
                            paired_name = f"{prefix} 2.4G Guest"
                        
                        # Nếu có paired_name và chưa tồn tại
                        if paired_name and paired_name not in self.existing_names:
                            self.existing_names.append(paired_name)
                            return [name, paired_name]  # Trả về cả 2 tên
                        return [name]  # Trả về 1 tên nếu không có cặp
                else:
                    # Với các băng tần khác không cần tạo cặp
                    name = f"{prefix} {band}"
                    if name not in self.existing_names:
                        self.existing_names.append(name)
                        return [name]  # Trả về 1 tên
            
    def generate_random_password(self):
        templatePassword = ["12345678", "22222222", "12356789", "camonquykhach", "xincamonquykhach", 
                           "123456789", "87654321", "11111111", "11223344", "55555555", "99999999", 
                           "11112222", "22223333", "33334444", "44445555", "55556666", "66667777",
                           "77778888", "88889999", "12341234", "56785678"]
        return random.choice(templatePassword)
    
    async def disable_wifi(self, browser: PlaywrightAPI):
        i = 3  # Start from index 3
        while True:  # Loop indefinitely
            selector = f"(//button[text()='Disable'])[{i}]"
            hasDisabled = await browser.element_exists(selector)
            if hasDisabled:            
                await browser.click(selector)  
                await browser.sleep(5)
                i += 1  # Increment counter
            else:
                break  # Break when no more Disable buttons found
      
    async def remove_wifi(self, browser: PlaywrightAPI):
        hasRemove = True
        while hasRemove:
            hasRemove = await browser.element_exists("(//button[text()='Remove'])[3]")
            if hasRemove:            
                await browser.click("(//button[text()='Remove'])[3]")  
                await browser.sleep(5)

    async def run_browser_tasks(
        self, browser: PlaywrightAPI, profile_name: str
    ) -> None:
        """Execute browser automation tasks"""
        try:
            passrouter = "hailata111"
            
            self.browser_manager.status_info("Go to admin...")
            await browser.open_url("http://192.168.1.1/cgi-bin/luci/admin/network/wireless")
            self.browser_manager.status_info("Waiting load done...")
            
            needlogin = await browser.element_exists('//h4[text()="Authorization Required"]')
            if needlogin:
                await browser.fill('//input[@id="luci_password"]', passrouter)
                await browser.click('//button[text()="Log in"]')
                await browser.sleep(3)
            
            #  Only disable wifi if it is enabled
            onlyDisable = True
            if onlyDisable:
                await self.disable_wifi(browser)
                self.browser_manager.status_success("Load done!")
                await browser.sleep(2)
                return 
            
            # Remove wifi if it exists
            onlyRemove = False
            if onlyRemove:
                await self.remove_wifi(browser)
                self.browser_manager.status_success("Load done!")
                await browser.sleep(2)
                return
            
            # Lấy danh sách tên wifi (có thể là 1, 2 hoặc 5 tên nếu là trường hợp "Lau")
            wifi_names = self.generate_random_wifi_name()
            
            # Hiển thị thông báo về số lượng wifi sẽ thêm
            self.browser_manager.status_info(f"Chuẩn bị thêm {len(wifi_names)} wifi...")
            if len(wifi_names) == 5:
                self.browser_manager.status_info(f"Đã phát hiện dạng 'Lau': {', '.join(wifi_names)}")
            
            # Sử dụng cùng một mật khẩu cho tất cả wifi trong cùng một nhóm
            wifi_password = self.generate_random_password()
            
            # Lặp qua từng tên wifi để add
            for index, wifi_name in enumerate(wifi_names):
                # Đợi cho button "Add" xuất hiện
                while True:
                    ok = await browser.wait_for_selector("(//button[text()='Add'])[2]")
                    if ok:
                        break
                    await browser.sleep(1)
                
                self.browser_manager.status_info(f"Click add for {wifi_name} ({index+1}/{len(wifi_names)})...")    
                await browser.click("(//button[text()='Add'])[2]")
                
                self.browser_manager.status_info(f"Setting name: {wifi_name}...")    
                await browser.fill('//input[@value="OpenWrt"]', value=wifi_name)
                
                self.browser_manager.status_info("Click unspecified...")    
                await browser.click("//em[text()='unspecified']")
                
                self.browser_manager.status_info("Click Lan...")  
                await browser.click('//li[@data-value="lan"]')  
                await browser.click('//li[@data-value="wan"]')
                await browser.sleep(1)
                
                self.browser_manager.status_info("Click Wireless Security...") 
                await browser.click("//a[text()='Wireless Security']")
                await browser.sleep(1)
                
                self.browser_manager.status_info("Setting encryption...") 
                await browser.select_option("//div[label[text()='Encryption']]//*[@class='cbi-input-select']", value='psk2')
                
                self.browser_manager.status_info("Setting password...") 
                await browser.fill('(//input[@type="password"])[4]', value=wifi_password)
                
                self.browser_manager.status_info("Click Advanced Settings...") 
                await browser.click("(//a[text()='Advanced Settings'])[last()]")
                await browser.sleep(1)
                self.browser_manager.status_info("Setting MAC address...") 
                # await browser.click("//li[text()='driver default (A2:21:4D:B6:0C:24)']")
                await browser.click("//li[text()='driver default (undefined)']")
                await browser.sleep(1)
                self.browser_manager.status_info("Setting random MAC...") 
                await browser.click("//li[text()='randomly generated']")
                self.wifi_added.append({"name": wifi_name, "password": wifi_password})
                await browser.click("(//button[text()='Save'])[2]")
                
                # Thông báo khi thêm thành công từng wifi
                self.browser_manager.status_success(f"Đã thêm thành công {wifi_name} với mật khẩu: {wifi_password} ({index+1}/{len(wifi_names)})")
                                
            # Hiển thị tổng hợp khi hoàn thành tất cả
            if len(wifi_names) > 1:
                self.browser_manager.status_success(f"Đã thêm thành công {len(wifi_names)} wifi với mật khẩu: {wifi_password}")
                
            self.browser_manager.status_info("Saving configuration...") 
            await browser.click("(//li[text()='Save & Apply'])")
            await browser.sleep(10)
            
            
        except Exception as e:
            self.browser_manager.status_error("Error during automation", e)
            raise
        
        finally:
            if self.wifi_added:
                wifi_list = "\n".join([f"- {wifi['name']} (pass: {wifi['password']})" for wifi in self.wifi_added])
                console.print(f"\n[bold green]Danh sách WiFi đã thêm:[/bold green]\n{wifi_list}")
                
                # Lưu danh sách wifi vào file wifi.txt
                try:
                    wifi_file_path = os.path.join(os.getcwd(), "wifi.txt")
                    mode = "a" if os.path.exists(wifi_file_path) else "w"
                    
                    with open(wifi_file_path, mode, encoding="utf-8") as wifi_file:
                        # Thêm dòng phân cách với thời gian nếu là phiên thêm mới
                        if mode == "a":
                            wifi_file.write(f"\n--- Thêm wifi mới lúc: {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
                        else:
                            wifi_file.write(f"--- Danh sách wifi tạo lúc: {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
                        
                        # Ghi từng wifi vào file, mỗi wifi một dòng
                        for wifi in self.wifi_added:
                            wifi_file.write(f"{wifi['name']}, {wifi['password']}\n")
                    
                    console.print(f"[bold green]Đã lưu danh sách wifi vào file:[/bold green] {wifi_file_path}")
                except Exception as e:
                    console.print(f"[bold red]Lỗi khi lưu danh sách wifi vào file:[/bold red] {str(e)}")
            else:
                console.print("\n[bold yellow]Không có WiFi nào được thêm.[/bold yellow]")


class Main:
    """Main application class"""

    def __init__(self):
        self.config = ConfigManager.load_config()
        self.browser_manager = BrowserManager()
        self.automation_task = AutomationTask(self.browser_manager)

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
        browser = None
        retries = 0

        try:
            while retries <= self.config.get("time_retry", DEFAULT_TIME_RETRY):
                try:
                    if retries > 0:
                        self.browser_manager.status_info("Retrying...")

                    browser = await self.browser_manager.setup_browser(profile.path if profile else None)
                    self.browser_manager.status_info("Connected")

                    await self.automation_task.run_browser_tasks(browser, profile.name if profile else "Default Browser")
                    break

                except asyncio.CancelledError:
                    self.browser_manager.status_warning("Stopping...")
                    break
                except Exception as e:
                    if MODE == "Debug":
                        self.browser_manager.status_error("\nDebug mode - Error", e)
                        for _ in range(1800):
                            if exit_flag:
                                break
                            await asyncio.sleep(1)
                    else:
                        retries += 1
                        self.browser_manager.status_error(
                            f"Error (Retry {retries}/{self.config.get('time_retry', DEFAULT_TIME_RETRY)})", 
                            e
                        )
                        if retries > self.config.get("time_retry", DEFAULT_TIME_RETRY):
                            self.browser_manager.status_error("Error (Max retries reached)", e)
                            break
                        await asyncio.sleep(1)

        finally:
            await self.browser_manager.cleanup(browser)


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


def setup_signal_handlers():
    """Setup signal handlers for graceful shutdown"""
    def signal_handler(signum, frame):
        # Create a task to handle exit in the asyncio event loop
        if asyncio.get_event_loop().is_running():
            asyncio.create_task(handle_exit())
        else:
            # If event loop is not running, exit immediately
            console.print("\n[bold red]Force exiting...[/bold red]")
            os._exit(1)
            
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # On Windows, we can also handle CTRL_CLOSE_EVENT
    if platform.system() == "Windows":
        try:
            signal.signal(signal.CTRL_CLOSE_EVENT, signal_handler)
        except AttributeError:
            pass  # Not available on all Python versions
    
if __name__ == "__main__":
    try:
        os.system("cls" if platform.system() == "Windows" else "clear")
        
        # Setup signal handlers
        setup_signal_handlers()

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

        main = Main()
        asyncio.run(main.start())

    except Exception as e:
        console.print(f"[red]Error app: {e}[/red]")
        sys.exit(1)
    finally:
        console.print("\n[bold green]Run Done ![/bold green]\n")
        os._exit(0)
