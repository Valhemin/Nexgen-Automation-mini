import os
import asyncio
import json
import sys
import platform
import signal
import logging
import time
import random
import string
import uiautomator2 as u2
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
        self.existing_names = []
        
        
        

    
    def drag_element(self, d, resource_id, start_x, start_y, end_x, end_y, duration=1):
        # Tìm phần tử cần kéo theo resourceId
        if d(resourceId=resource_id).exists:
            print(f"Đã tìm thấy phần tử với resourceId '{resource_id}'.")
            
            # Lấy tọa độ của phần tử
            element = d(resourceId=resource_id)
            bounds = element.bounds()  # Gọi phương thức bounds() để lấy tọa độ
            element_center_x = (bounds[0] + bounds[2]) // 2  # Sử dụng index 0 và 2 cho left và right
            element_center_y = (bounds[1] + bounds[3]) // 2  # Sử dụng index 1 và 3 cho top và bottom
            
            # Tạo các tọa độ ngẫu nhiên cho vị trí bắt đầu và kết thúc trong phạm vi đã cho
            random_start_x = random.randint(element_center_x - 100, element_center_x + 100)  # Vị trí bắt đầu ngẫu nhiên
            random_start_y = random.randint(element_center_y - 100, element_center_y + 100)  # Vị trí bắt đầu ngẫu nhiên
            random_end_x = random.randint(element_center_x - 150, element_center_x + 150)  # Vị trí kết thúc ngẫu nhiên
            random_end_y = random.randint(element_center_y - 150, element_center_y + 150)  # Vị trí kết thúc ngẫu nhiên
            
            # Giữ chuột ở vị trí bắt đầu và kéo đến điểm kết thúc
            print(f"Giữ chuột tại ({random_start_x}, {random_start_y}) và kéo đến ({random_end_x}, {random_end_y})...")
            
            # Thực hiện kéo (swipe) từ vị trí của phần tử đến điểm kết thúc
            d.touch.down(random_start_x, random_start_y)  # Giữ chuột ở điểm bắt đầu
            time.sleep(0.5)  # Đợi một chút để chắc chắn giữ chuột
            d.touch.move(random_end_x, random_end_y)  # Kéo đến điểm kết thúc
            time.sleep(0.5)  # Đợi một chút trước khi thả chuột
            d.touch.up(random_end_x, random_end_y)  # Thả chuột ở tọa độ kết thúc
            
            print(f"Đã kéo phần tử từ ({random_start_x}, {random_start_y}) đến ({random_end_x}, {random_end_y}).")
        else:
            print(f"Không tìm thấy phần tử với resourceId '{resource_id}'.")

    def connect_wifi(self, ssid, password, device_id=None):
        # Kết nối tới thiết bị
        d = u2.connect(device_id) if device_id else u2.connect()

        # Mở App Seting
        d.app_start("com.android.settings")
        time.sleep(2)

        # Truy cập mục Wi-Fi (tùy dòng máy, có thể là "Wi-Fi" hoặc "Network & Internet")
        if d(text="Kết nối").exists:
            d(text="Kết nối").click()
        else:
            print("Không tìm thấy mục Wi-Fi trong Cài đặt.")
            return

        print("Đã vào mục Wi-Fi.")

        time.sleep(2)
        if d(text="Wi-Fi").exists:
            d(text="Wi-Fi").click()
        else:
            print("Không tìm thấy mục Wi-Fi trong Cài đặt.")
            return
        # Tìm và click vào tên Wi-Fi cần kết nối
        time.sleep(2)
        if d(text=ssid).exists(5):
            d(text=ssid).click()
        else:
            print(f"Không tìm thấy Wi-Fi có tên '{ssid}'")
            return

        time.sleep(1)

        # Nếu có hiện khung nhập mật khẩu
        if d.xpath('//*[@resource-id="com.android.settings:id/input_password"]').exists:
            d.xpath('//*[@resource-id="com.android.settings:id/input_password"]').set_text(password)

            time.sleep(0.5)

            # Bấm nút "Kết nối"
            if d(text="Kết nối").exists:
                d(text="Kết nối").click()
            elif d(text="Connect").exists:
                d(text="Connect").click()
            else:
                print("Không tìm thấy nút Kết nối.")
        else:
            print("Không thấy khung nhập mật khẩu. Có thể đã kết nối trước đó hoặc Wi-Fi không yêu cầu mật khẩu.")

        print(f"Đang cố gắng kết nối tới '{ssid}'...")

        if d.xpath(f'//*[@text="{ssid}"]').exists:
            print(f"Đã kết nối tới '{ssid}'...")

        time.sleep(10)
        # Roam

        print(f"Bắt đầu add wifi cho Roam '{ssid}'...")
        d.press("home")
        print("Quay về màn hình chính...")

        if d(text="Roam").exists(5):
            print("Đã tìm thấy ứng dụng 'Roam'. Click vào Roam app...")
            d(text="Roam").click()

        if d(resourceId="com.dapp.metablox:id/rfl_event").exists(10):
            print("Đã tìm thấy 'rfl_event'. Click vào 'add wifi'...")
            d(resourceId="com.dapp.metablox:id/rfl_event").click()
        
        if d(resourceId="com.dapp.metablox:id/rll_own_wifi").exists(10):
            print("Đã tìm thấy 'rll_own_wifi'. Click vào Wi-Fi của tôi...")
            d(resourceId="com.dapp.metablox:id/rll_own_wifi").click()

        if d(resourceId="com.dapp.metablox:id/ret_password").exists(10):
            print("Đã tìm thấy trường nhập mật khẩu. Nhập mật khẩu...")
            d(resourceId="com.dapp.metablox:id/ret_password").set_text(password)
                        
            # Bấm vào xác nhận
            print("Đang bấm xác nhận sau khi nhập mật khẩu...")
            d.xpath('//android.widget.ScrollView/android.widget.LinearLayout[1]/android.widget.FrameLayout[1]').click()
            print("Đã nhập mật khẩu và bấm xác nhận.")
            time.sleep(5)
            # Sau khi bấm xác nhận, di chuyển bản đồ
            print("Bắt đầu di chuyển bản đồ...")
            resource_id = "com.dapp.metablox:id/fl_content"  # ResourceId của phần tử cần kéo

            # Tạo tọa độ ngẫu nhiên cho điểm bắt đầu và kết thúc trong phạm vi
            repeat_times = random.randint(1, 10)

            for _ in range(repeat_times):
                start_x = random.randint(100, 2500)
                start_y = random.randint(100, 2500)
                end_x = random.randint(2500, 3000)
                end_y = random.randint(500, 3000)

                print(f"[{_+1}/{repeat_times}] Drag from ({start_x}, {start_y}) to ({end_x}, {end_y})")
                self.drag_element(d, resource_id, start_x, start_y, end_x, end_y)

                time.sleep(random.uniform(0.2, 1.0))  # Optional: nghỉ ngẫu nhiên 0.2 - 1s giữa các lần kéo
            time.sleep(5)
            if d(resourceId="com.dapp.metablox:id/rtv_confirm").exists(10):
                d(resourceId="com.dapp.metablox:id/rtv_confirm").click()
                print("Click Confirm")
            time.sleep(2)
            if d(resourceId="com.dapp.metablox:id/rtv_add").exists(5):
                d(resourceId="com.dapp.metablox:id/rtv_add").click()
                print("Click Add wifi")
            if d(resourceId="com.dapp.metablox:id/rtv_i_accept").exists(5):
                print("Click accept")
                d(resourceId="com.dapp.metablox:id/rtv_i_accept").click()
            if d(resourceId="android:id/button1").exists(30):
                print("Click kết nối")
                d(resourceId="android:id/button1").click()
                # Đợi phần tử "Go it" xuất hiện sau khi click
            print("Đợi phần tử 'Go it' xuất hiện...")
            time.sleep(2)
            if d(resourceId="com.dapp.metablox:id/rtv_got_it").exists(30):
                print("Đã tìm thấy phần tử 'Go it'. Click vào nó...")
                d(resourceId="com.dapp.metablox:id/rtv_got_it").click()

            if  d(resourceId="com.dapp.metablox:id/rtv_done").exists(30):
                print("Đã tìm thấy phần tử 'Done'. Click vào nó...")
                d(resourceId="com.dapp.metablox:id/rtv_done").click()

            time.sleep(5)
            if  d(resourceId="com.dapp.metablox:id/tv_event").exists(30):
                print("Đã tìm thấy phần tử 'Check in bot'. Click vào nó...")
                d(resourceId="com.dapp.metablox:id/tv_event").click()
            if  d(resourceId="com.dapp.metablox:id/rtv_check_in").exists(30):
                print("Đã tìm thấy phần tử 'Check in'. Click vào nó...")
                d(resourceId="com.dapp.metablox:id/rtv_check_in").click()
            if  d(resourceId="com.dapp.metablox:id/rtv_sign").exists(30):
                print("Đã tìm thấy phần tử 'Confirm'. Click vào nó...")
                d(resourceId="com.dapp.metablox:id/rtv_sign").click()
            if  d(resourceId="com.dapp.metablox:id/rtv_got_it").exists(30):
                print("Đã tìm thấy phần tử 'Confirm'. Click vào nó...")
                d(resourceId="com.dapp.metablox:id/rtv_got_it").click()
            if d(resourceId="com.dapp.metablox:id/img_point").exists(30):
                print("Đã tìm thấy phần tử '10 point'. Click vào nó...")
                d(resourceId="com.dapp.metablox:id/img_point").click()
            if  d(resourceId="com.dapp.metablox:id/rtv_got_it").exists(30):
                print("Đã tìm thấy phần tử 'Confirm'. Click vào nó...")
                d(resourceId="com.dapp.metablox:id/rtv_got_it").click()
            if  d(resourceId="com.dapp.metablox:id/rtv_done").exists(30):
                print("Đã tìm thấy phần tử 'Done'. Click vào nó...")
                d(resourceId="com.dapp.metablox:id/rtv_done").click()
            time.sleep(5)
            d.press("home")
            time.sleep(1)

            # Mở giao diện các ứng dụng gần đây
            d.press("recent")
            time.sleep(2)

            # Bấm nút "Xóa tất cả" (Clear all)
            if d(resourceId="com.sec.android.app.launcher:id/clear_all_button").exists(5):
                d(resourceId="com.sec.android.app.launcher:id/clear_all_button").click()
                print("Đã xóa toàn bộ ứng dụng đang chạy.")
            elif d(description="Clear all").exists:  # Nếu dùng English
                d(description="Clear all").click()
                print("Đã xóa toàn bộ ứng dụng đang chạy.")
            else:
                print("Không tìm thấy nút 'Xóa tất cả'. Có thể thiết bị không hỗ trợ.")

    def generate_random_wifi_name(self):
        def random_string():
            return ''.join(random.choices(string.ascii_uppercase, k=3))

        prefixes = [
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
        
        while True:
            name = f"{random.choice(prefixes)}_{random_string()}{random.randint(100, 999)}"
            if name not in self.existing_names:
                self.existing_names.append(name)
                return name

    # Only edit this function
    async def _run_browser_tasks(self, browser: PlaywrightAPI, profile_name):
            wifi_password = 'nextgensoft'
            device_id = "R9JN70KQM9J"  # Hoặc "R9JN70KQM9J" nếu cần chỉ định
        
            self.status[profile_name] = ("Go to admin...", "yellow")
            await browser.open_url("http://192.168.2.1/cgi-bin/luci/admin/network/wireless")
            
            self.status[profile_name] = ("Waiting load done...", "yellow")
            while True:
                wifi_name = self.generate_random_wifi_name()
                while True:
                    ok = await browser.wait_for_selector("//button[text()='Add']")
                    if ok:
                        break
                    await browser.sleep(1)
                
                self.status[profile_name] = ("Click add...", "yellow")    
                await browser.click("//button[text()='Add']")
                
                self.status[profile_name] = ("Generate name wifi...", "yellow")    
                await browser.fill('//input[@value="OpenWrt"]', value=wifi_name)
                
                self.status[profile_name] = ("Click unspecified...", "yellow")    
                await browser.click("//em[text()='unspecified']")
                
                self.status[profile_name] = ("Click Lan...", "yellow")  
                await browser.sleep(2)
                await browser.click('//li[@data-value="lan"]')  
                await browser.click('//li[@data-value="wan"]')
                
                await browser.sleep(2)
                
                self.status[profile_name] = ("Click //a[text()='Wireless Security']...", "yellow") 
                await browser.click("//a[text()='Wireless Security']")
                
                self.status[profile_name] = ("Click //option[text()='No Encryption (open network)'] ...", "yellow") 
                await browser.select_option("//div[label[text()='Encryption']]//*[@class='cbi-input-select']", value='psk2')
                
                self.status[profile_name] = ("Input //input[@id='widget.cbid.wireless.wifinet12._wpa_key']...", "yellow") 
                await browser.fill('(//input[@type="password"])[4]', value=wifi_password)
                
                self.status[profile_name] = ("Click (//a[text()='Advanced Settings'])[last()]...", "yellow") 
                await browser.click("(//a[text()='Advanced Settings'])[last()]")
                await browser.sleep(5)
                self.status[profile_name] = ("Click //li[text()='driver default (undefined)']...", "yellow") 
                # await browser.click("//li[text()='driver default (A2:21:4D:B6:0C:24)']")
                await browser.click("//li[text()='driver default (undefined)']")

                await browser.sleep(2)
                self.status[profile_name] = ("Click //li[text()='randomly generated']...", "yellow") 
                await browser.click("//li[text()='randomly generated']")
                
                self.status[profile_name] = ("Click Save...", "yellow") 
                await browser.click("(//button[text()='Save'])[last()]")
                await browser.sleep(10)
                self.status[profile_name] = ("Click Disabled...", "yellow") 
                await browser.click("(//button[text()='Disable'])[1]") 
            
                await browser.sleep(15)
                self.status[profile_name] = ("Done!", "bold green")
            
                self.connect_wifi(wifi_name, wifi_password, device_id)
        
        
        
        
        
        
        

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
                    if mode == 'Debug':
                        self.status[profile_name] = (f"\nDebug mode - Error: {str(e)}", "bold red")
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

        asyncio.sleep(3)
        os.system("cls" if platform.system() == "Windows" else "clear")
        asyncio.sleep(1)
        
        console.print("\n[bold green]Welcome to Nextgen Automation Team![/bold green]")
        console.print("\n[bold green]Starting the program... (Ctrl + C onetime to stop the program)[/bold green]\n")

        asyncio.run(main_wrapper())

    except Exception as e:
        console.print(f"[red]Error app: {e}[/red]")
        sys.exit(1)
    finally:
        console.print("\n[bold green]Run Done ![/bold green]\n")
        os._exit(0)