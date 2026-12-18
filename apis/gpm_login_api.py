import requests
import asyncio
import pyautogui
import math
import random
from typing import TypedDict, Union, Literal, Optional

class ResOpenProfileData(TypedDict):
    remoteDebuggingAddress: str
   
class ResponseGetProfilesData(TypedDict):
    id: str
    name: str
    raw_proxy: str
    browser_type: str
    browser_version: str
    group_id: str
    profile_path: str
    note: str
    created_at: str

class ResponseGetGroupsData(TypedDict):
    id: int
    name: str
    sort: int
    created_by: int
    created_at: str
    updated_at: str

class NewProfileData(TypedDict):
    profile_name: str
    group_id: Optional[int]
    raw_proxy: Optional[str]
    startup_urls: Optional[str]
    note: Optional[str]
    color: Optional[str]
    user_agent: Optional[Union[Literal['auto'], str]]


class GPMLoginAPI():
    API_START_PATH = "/api/v3/profiles/start"
    API_STOP_PATH = "/api/v3/profiles/close"
    API_GET_PROFILES = "/api/v3/profiles"
    API_GET_GROUPS = "/api/v3/groups"
    API_UPDATE_PROFILE = "/api/v3/profiles/update"
    
    def __init__(self, apiUrl: str = 'http://127.0.0.1:19995', runHideUi: bool = False):
        super().__init__()
        self._apiUrl = apiUrl
        self._runHideUi = runHideUi

    def start(self, profileId: str, isOneProfile: bool = False, winScale: float = 0.8, winPos: str = '0,0', winSize: str = '400,500', target_platform: str = 'general') -> ResOpenProfileData:
        try:
            addinationArgs = []
            
            if(isOneProfile):
                url = f"{self._apiUrl}{self.API_START_PATH}/{profileId}?win_scale=1&win_pos={winPos}&win_size=1200,1200"
            else:
                url = f"{self._apiUrl}{self.API_START_PATH}/{profileId}?win_scale={winScale}&win_pos={winPos}&win_size={winSize}"
            
            # Thay thế cách tạo stealth_args bằng phương thức mới
            base_args = ['--no-first-run', '--no-default-browser-check', '--metrics-recording-only',
                        '--hide-crash-restore-bubble', '--mute-audio', '--turn-off-whats-new', '--gpm-disable-machine-id']
            
            # Tạo stealth_args ngẫu nhiên và tối ưu
            stealth_args = self.get_optimized_stealth_args(target_platform)
            
            # Kết hợp các args
            all_args = base_args + stealth_args
            addinationArgs.extend(all_args)
                   
            if self._runHideUi:
                headless_args = [
                    '--headless=new',  # New headless mode
                    '--disable-gpu',   # Disable GPU hardware acceleration
                    '--hide-scrollbars',
                    '--disable-notifications',
                    '--disable-popup-blocking'
                ]
                addinationArgs.extend(headless_args)
             
            url += f"&addination_args={' '.join(addinationArgs)}"
            
            resp = requests.get(url, timeout=(5, 60)).json()
            if(resp != None):
                status = bool(resp['success'])
                if(status):
                    resp = resp['data']
                    return resp["remote_debugging_address"]
                else:
                    if resp['message'] == 'ALREADY_OPEN':
                        # A pre-existing session belongs to another caller.
                        return None
                    else:
                        raise Exception(f'Profile with id - {profileId}, Error - {resp["message"]}')
                    
        except Exception as e:
            print(f"{str(e)}")
            return None
            
        except asyncio.CancelledError:
            return None
    
    def stop(self, profileId: str):
        url = f"{self._apiUrl}{self.API_STOP_PATH}/{profileId}"
        requests.get(url, timeout=(5, 15)).raise_for_status()

    def get_profiles(self, groupId: int = 1, sort: Literal[0,1,2,3] = 2, newApiUrl: str = None) -> ResponseGetProfilesData:
        try:
            if newApiUrl:
                self._apiUrl = newApiUrl
            url = f"{self._apiUrl}{self.API_GET_PROFILES}?group_id={groupId}&sort={sort}&per_page=100000"
            resp = requests.get(url, timeout=(5, 60)).json()
            if(resp != None):
                success = bool(resp['success'])
                if(success):
                    return resp['data']
            return []
        except Exception as e:
            print(f"Lỗi khi lấy profiles: {e}")
            return []
    
    def get_groups(self) -> ResponseGetGroupsData:
        try:
            url = f"{self._apiUrl}{self.API_GET_GROUPS}"
            resp = requests.get(url, timeout=(5, 60)).json()
            if(resp != None):
                success = bool(resp['success'])
                if(success):
                    return resp['data']
            return []
        except Exception as e:
            print(f"Lỗi khi lấy groups: {e}")
            return []

    def update_profile(self, profileId: str, newData: NewProfileData):
        try:
            url = f"{self._apiUrl}{self.API_UPDATE_PROFILE}/{profileId}"
            requests.post(url, json=newData, timeout=(5, 15))
        except Exception as e:
            print(f"Lỗi khi update profile {profileId}: {e}")
            return None
        
    def get_screen_size(self) -> tuple[int, int]:
        """Lấy kích thước màn hình."""
        return pyautogui.size()
    
    def calculate_window_layout(self, profiles_selected: list[dict], max_workers: int) -> list[dict]:
        """
        Tính toán layout cho các cửa sổ browser theo hàng ngang,
        với profile đầu tiên lớn hơn các profile còn lại
        """
        screen_width, screen_height = self.get_screen_size()
        window_configurations = []
        
        # Các thông số cơ bản
        PADDING = 5
        TASKBAR_HEIGHT = 60
        usable_height = screen_height - TASKBAR_HEIGHT
        usable_width = screen_width
        
        # Kích thước cửa sổ
        MAIN_MIN_WIDTH = 600
        MAIN_MAX_WIDTH = 800
        MAIN_MIN_HEIGHT = 600
        MAIN_MAX_HEIGHT = 800
        
        SECONDARY_MIN_WIDTH = 400
        SECONDARY_MAX_WIDTH = 600
        SECONDARY_MIN_HEIGHT = 400
        SECONDARY_MAX_HEIGHT = 600
        
        # Trường hợp đặc biệt: Chỉ có 1 profile
        if len(profiles_selected) == 1:
            optimal_width = min(MAIN_MAX_WIDTH, usable_width - 2*PADDING)
            optimal_height = min(MAIN_MAX_HEIGHT, usable_height - 2*PADDING)
            
            return [{
                'id': profiles_selected[0]['id'],
                'winScale': 1.0,
                'winPos': f"{PADDING},{PADDING}",
                'winSize': f"{optimal_width},{optimal_height}"
            }]
        
        # Xử lý theo batch
        active_profiles = profiles_selected[:max_workers]
        
        # Số lượng profile phụ
        num_secondary = len(active_profiles) - 1
        
        # Tính toán kích thước và vị trí của cửa sổ chính
        main_profile = active_profiles[0]
        main_width = min(MAIN_MAX_WIDTH, max(MAIN_MIN_WIDTH, usable_width // 3))
        main_height = min(MAIN_MAX_HEIGHT, max(MAIN_MIN_HEIGHT, usable_height - 2*PADDING))
        
        # Thêm cấu hình cho cửa sổ chính
        window_configurations.append({
            'id': main_profile['id'],
            'winScale': 1.0,
            'winPos': f"{PADDING},{PADDING}",
            'winSize': f"{int(main_width)},{int(main_height)}"
        })
        
        # Nếu còn profile phụ
        if num_secondary > 0:
            # Tính toán không gian còn lại cho các cửa sổ phụ
            remaining_width = usable_width - main_width - 3*PADDING  # Thêm padding giữa cửa sổ chính và phụ
            
            # Số cửa sổ phụ tối đa trên mỗi hàng
            max_cols = max(1, min(num_secondary, 
                          remaining_width // SECONDARY_MIN_WIDTH))
            
            # Số hàng cần thiết
            rows = math.ceil(num_secondary / max_cols)
            
            # Tính kích thước tối ưu cho cửa sổ phụ
            secondary_width = min(SECONDARY_MAX_WIDTH, 
                               max(SECONDARY_MIN_WIDTH, 
                                  (remaining_width - (max_cols-1)*PADDING) // max_cols))
            
            secondary_height = min(SECONDARY_MAX_HEIGHT, 
                                max(SECONDARY_MIN_HEIGHT, 
                                   (usable_height - (rows-1)*PADDING) // rows))
            
            # Vị trí bắt đầu cho cửa sổ phụ (bên phải cửa sổ chính, với khoảng cách rõ ràng)
            start_x = main_width + 2*PADDING
            
            # Thêm cấu hình cho các cửa sổ phụ
            for i, profile in enumerate(active_profiles[1:]):
                # Sắp xếp theo hàng ngang
                col = i % max_cols
                row = i // max_cols
                
                x = start_x + col * (secondary_width + PADDING)
                y = PADDING + row * (secondary_height + PADDING)
                
                window_configurations.append({
                    'id': profile['id'],
                    'winScale': 0.9,
                    'winPos': f"{int(x)},{int(y)}",
                    'winSize': f"{int(secondary_width)},{int(secondary_height)}"
                })
        
        return window_configurations
    
    def get_optimized_stealth_args(self, target_platform='general'):
        """
        Trả về bộ flags được tối ưu hóa dựa trên nền tảng mục tiêu
        và thêm tính ngẫu nhiên để tránh tạo ra fingerprint nhất quán
        """
        # Flags cốt lõi không thể bỏ qua
        essential_flags = [
            '--disable-infobars',
            '--no-default-browser-check',
            '--max-vertex-uniform=4228',
            '--max-fragment-uniform=984',
            '--uniform2f-noise=-1'
        ]
        
        # Flags phổ biến, quan trọng
        common_flags = [
            '--disable-background-timer-throttling',
            '--disable-backgrounding-occluded-windows',
            '--disable-renderer-backgrounding',
            '--disable-features=IsolateOrigins,site-per-process'
        ]
        
        # Flags hiệu suất (chọn một số)
        performance_flags = [
            '--disable-hang-monitor',
            '--disable-ipc-flooding-protection',
            '--disable-breakpad',
            '--disable-client-side-phishing-detection',
            '--disable-component-extensions-with-background-pages',
            '--disable-default-apps',
            '--disable-dev-shm-usage',
            '--disable-domain-reliability'
        ]
        
        # Flags ẩn dấu vết (chọn một số)
        fingerprinting_flags = [
            '--disable-webgl',
            '--disable-canvas-aa',
            '--disable-features=ScriptStreaming',
            '--disable-speech-api',
            '--disable-webrtc-hw-decoding',
            '--disable-webrtc-hw-encoding',
            '--disable-permissions-api'
        ]
        
        # Flag đặc biệt cho từng nền tảng
        platform_specific = {
            'cloudflare': [
                '--disable-features=SitePerProcess',
                '--enable-encrypted-client-hello',
                '--enable-quic'
            ],
            'recaptcha': [
                '--disable-accelerated-video-decode',
                '--enable-smooth-scrolling',
                '--use-fake-ui-for-media-stream'
            ],
            'general': []
        }
        
        # Lựa chọn ngẫu nhiên một số flags để tránh pattern nhận dạng
        selected_performance = random.sample(performance_flags, 
                                        min(len(performance_flags), 
                                            random.randint(3, len(performance_flags))))
                                            
        selected_fingerprint = random.sample(fingerprinting_flags, 
                                        min(len(fingerprinting_flags), 
                                            random.randint(2, len(fingerprinting_flags))))
        
        # Kết hợp tất cả flags
        all_flags = (essential_flags + 
                    common_flags + 
                    selected_performance + 
                    selected_fingerprint + 
                    platform_specific.get(target_platform, []))
        
        # Thêm ngẫu nhiên một số flags đặc biệt
        if random.random() > 0.5:
            all_flags.append('--js-flags="--noexpose_wasm"')
        
        if random.random() > 0.5:
            hw_concurrency = random.choice([2, 4, 6, 8])
            all_flags.append(f'--js-flags="--force-navigator-hardware-concurrency={hw_concurrency}"')
        
        if random.random() > 0.7:
            all_flags.append('--fingerprinting-canvas-measuretext-noise=0.0001')
        
        return all_flags