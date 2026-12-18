"""Router automation. Require explicit opt-in before opening a browser or changing Wi-Fi."""

import os
import random
import secrets
import string

from apis import PlaywrightAPI
from example_chrome import BrowserManager, Main as ChromeMain, run


def router_password():
    password = os.environ.get("ROAM_ROUTER_PASSWORD")
    if not password or os.environ.get("ROAM_ALLOW_WIFI_CHANGES") != "1":
        raise RuntimeError("ROAM Wi-Fi changes are disabled. Check the router settings first.")
    return password


class AutomationTask:
    """Handles automation tasks"""

    def __init__(self, browser_manager: BrowserManager):
        self.browser_manager = browser_manager
        self.existing_names = []
        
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
        return secrets.token_urlsafe(18)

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
        passrouter = router_password()
        try:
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
                await browser.click("(//button[text()='Save'])[2]")
                
                # Thông báo khi thêm thành công từng wifi
                self.browser_manager.status_success(f"Đã thêm thành công {wifi_name} ({index+1}/{len(wifi_names)})")
                                
            # Hiển thị tổng hợp khi hoàn thành tất cả
            if len(wifi_names) > 1:
                self.browser_manager.status_success(f"Đã thêm thành công {len(wifi_names)} wifi")
                
            self.browser_manager.status_info("Saving configuration...") 
            await browser.click("(//li[text()='Save & Apply'])")
            await browser.sleep(10)
            
            
        except Exception as e:
            self.browser_manager.status_error("Error during automation", e)
            raise


class Main(ChromeMain):
    task_type = AutomationTask


if __name__ == "__main__":
    try:
        router_password()
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
    run(Main)
