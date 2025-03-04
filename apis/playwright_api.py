from playwright.async_api import async_playwright, Page as AsyncPage, ElementHandle
import asyncio
import random
import os
import logging
from urllib.parse import urlparse
from typing import Optional, Dict, Any, List, Union, Literal, Callable

class PlaywrightAPI:
    def __init__(self, ws_endpoint: str):
        """
        Args:
            ws_endpoint: Remote debugging websocket URL or address (e.g. 127.0.0.1:9222)
        """
        self.remote_debug = ws_endpoint
        self.browser = None
        self.context = None
        self.page = None
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.quit_all()
        
    async def connect(self):
        try:
            self.playwright = await async_playwright().start()
            # Thêm http:// nếu không có
            debug_url = self.remote_debug
            if not debug_url.startswith(('http://', 'https://')):
                debug_url = f"http://{debug_url}"
                
            self.browser = await self.playwright.chromium.connect_over_cdp(
                 debug_url,
                timeout=30000
            )
            
            # Lấy context hiện có
            contexts = self.browser.contexts
            if contexts:
                self.context = contexts[0]
                # Lấy page đầu tiên đã có
                pages = self.get_all_pages()
                if pages:
                    self.page = pages[0]
                    return self.page
                
            # Nếu không có context hoặc page nào, tạo mới
            if not self.context:
                self.context = await self.browser.new_context()
            self.page = await self.context.new_page()
            return self.page
            
        except Exception as e:
            logging.error(f"Failed to connect to browser: {e}")
            await self.quit_all()
            raise
    
    """Dưới đây là 3 hàm dùng để chạy cùng lúc nhiều auto, không phải để chuyển tab"""
    async def new_page(self) -> AsyncPage:
        """Create and return a new page in the current browser context"""
        return await self.context.new_page()
    
    async def get_page_default(self) -> AsyncPage:
        """Get the default page in the current browser context"""
        return await self.page

    async def get_all_pages(self) -> List[AsyncPage]:
        """Get all open pages"""
        return await self.context.pages

    async def switch_page(self, page_index: int):
        """
        Switch to and focus on a specific page by index
        Args:
            page_index: Index of the page to switch to (0-based)
        """
        pages = await self.get_all_pages()
        if 0 <= page_index < len(pages):
            self.page = pages[page_index]
            await self.page.bring_to_front()
        else:
            raise ValueError(f"Invalid page index: {page_index}. Available pages: 0-{len(pages)-1}")

    # Navigation
    async def sleep(self, seconds: int):
        await asyncio.sleep(seconds)
        
    async def open_url(self, url: str, page: Optional[AsyncPage] = None, timeout: int = 40000, wait_until: Literal['commit', 'domcontentloaded', 'load', 'networkidle'] = "load"):
        target_page: AsyncPage = page if page else self.page
        await target_page.goto(url, wait_until=wait_until, timeout=timeout)
        
    async def reload(self, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.reload()
        
    async def get_current_url(self, page: Optional[AsyncPage] = None) -> str:
        """
        Lấy URL trang hiện tại
        """
        target_page: AsyncPage = page if page else self.page
        return await target_page.url
        
    async def go_back(self, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.go_back()
        
    async def close_tab(self, tab_index: int = None, url: str = None):
        """
        Close specified tab based on index or URL
        Args:
            tab_index: Index of tab to close
            url: URL pattern to match for closing tab
        """
        try:
            pages = await self.get_all_pages()
            
            # Trường hợp đóng tab dựa trên URL
            if url:
                # Tìm tất cả các tab có URL match với pattern
                matching_pages = [page for page in pages if url in page.url]
                
                if not matching_pages:
                    raise ValueError(f"No tab found with URL containing: {url}")
                
                for target_page in matching_pages:
                    # Nếu đang đóng tab hiện tại
                    if target_page == self.page:
                        await target_page.close()
                        # Chuyển sang tab đầu tiên còn lại nếu có
                        remaining_pages = await self.get_all_pages()
                        if remaining_pages:
                            self.page = remaining_pages[0]
                    else:
                        await target_page.close()
                return

            # Trường hợp không chỉ định index (đóng tab hiện tại)
            if tab_index is None:
                await self.page.close()
                # Chuyển sang tab đầu tiên còn lại nếu có
                remaining_pages = await self.get_all_pages()
                if remaining_pages:
                    self.page = remaining_pages[0]
                return

            # Trường hợp đóng tab theo index
            if 0 <= tab_index < len(pages):
                target_page = pages[tab_index]
                
                # Nếu đang đóng tab hiện tại
                if target_page == self.page:
                    await target_page.close()
                    remaining_pages = await self.get_all_pages()
                    if remaining_pages:
                        self.page = remaining_pages[0]
                else:
                    await target_page.close()
            else:
                raise ValueError(f"Invalid tab index: {tab_index}. Available tabs: 0-{len(pages)-1}")
            
        except Exception as e:
            raise Exception(f"Error closing tab: {str(e)}")

    async def quit_all(self):
        if self.page:
            await self.page.close()
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if hasattr(self, 'playwright'):
            await self.playwright.stop()

    # Interaction
    async def click(self, selector: str, page: Optional[AsyncPage] = None, button: Literal['left', 'middle', 'right'] = 'left', click_count: int = 1, delay: float = 0.5, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.click(selector, delay=delay, button=button, click_count=click_count, timeout=timeout)
        
    async def dblclick(self, selector: str, page: Optional[AsyncPage] = None, delay: float = 0.5, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.dblclick(selector, delay=delay, timeout=timeout)
        
    async def hover(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.hover(selector, timeout=timeout)
    
    async def click_and_hold(self, selector: str, delay: float = 1.0, page: Optional[AsyncPage] = None, timeout: int = 5000):
        """
        Click và giữ element trong n giây
        Args:
            selector: Selector của element
            delay: Thời gian giữ (giây)
            page: Optional specific page
        """
        target_page: AsyncPage = page if page else self.page
        
        # Di chuyển chuột đến element
        element = await target_page.query_selector(selector)
        if not element:
            raise Exception(f"Element not found: {selector}")
            
        # Lấy vị trí giữa element
        box = await element.bounding_box()
        x = box['x'] + box['width'] / 2
        y = box['y'] + box['height'] / 2
        
        # Click và giữ
        await target_page.mouse.move(x, y)
        await target_page.mouse.down()
        await self.sleep(delay)
        await target_page.mouse.up()

    async def hover_and_click(self, hover_selector: str, click_selector: str, delay: float = 1.0, timeout: int = 5000):
        """Hover over one element then click another"""
        await self.hover(hover_selector, timeout=timeout)
        await self.sleep(delay)
        await self.click(click_selector, timeout=timeout)
        
    async def touch_element(
        self,
        selector: str,
        page: Optional[AsyncPage] = None,
        is_tap_random: bool = False,
        num_position_tap: int = 1,
        tap_count: int = 100,
        time_limit: int | None = None,
        delay: float = 1,
        timeout: int = 5000
    ):
        """Nếu tap_count được truyền, hàm sẽ đếm số lần chạm và dừng khi đạt số lượng tap_count.
        Nếu chỉ có time_limit (ms), hàm sẽ chạm liên tục với khoảng cách giữa các lần chạm là 0 - 300ms cho đến khi hết thời gian time_limit.
        Nếu cả hai đều được truyền, hàm sẽ dừng khi đạt một trong hai điều kiện (đủ số lần chạm hoặc hết thời gian).
        Num position tap ý chỉ số vị trí chạm, mặc định là 1
        """
        try:
            target_page: AsyncPage = page if page else self.page
            script = f"""
            function eventTouch(element, isTapRandom, numPositionTap, tapCount, timeLimit) {{
            function createTouch(element, x, y) {{
                return new Touch({{
                    identifier: Date.now(),
                    target: element,
                    clientX: x,
                    clientY: y,
                    pageX: x + window.scrollX,
                    pageY: y + window.scrollY,
                    screenX: x + window.screenX,
                    screenY: y + window.screenY,
                }});
            }}

            function triggerTouch(element, x, y) {{
                const touch = createTouch(element, x, y);

                const touchEventStart = new TouchEvent("touchstart", {{
                    bubbles: true,
                    cancelable: true,
                    touches: [touch],
                    targetTouches: [touch],
                    changedTouches: [touch],
                }});

                element.dispatchEvent(touchEventStart);

                const touchEventEnd = new TouchEvent("touchend", {{
                    bubbles: true,
                    cancelable: true,
                    touches: [],
                    targetTouches: [],
                    changedTouches: [touch],
                }});

                element.dispatchEvent(touchEventEnd);
            }}

            function getRandomPosition(element) {{
                const rect = element.getBoundingClientRect();
                let x = rect.left + rect.width / 2;
                let y = rect.top + rect.height / 2;
                if (isTapRandom) {{
                    x = rect.left + Math.random() * rect.width;
                    y = rect.top + Math.random() * rect.height;
                }}
                return {{ x, y }};
            }}

            function tap(element, numPositionTap, tapCount, timeLimit ) {{
                const startTime = Date.now();
                let taps = 0;

                function performTap() {{
                    if (tapCount && taps >= tapCount) {{
                        return;
                    }}

                    if (timeLimit && (Date.now() - startTime) >= timeLimit) {{
                        return;
                    }}

                    // Perform taps with random positions
                    for (let i = 0; i < numPositionTap; i++) {{
                        const {{ x, y }} = getRandomPosition(element);
                        triggerTouch(element, x, y);  // Trigger touch at a new random position each time
                    }}

                    taps += 1;

                    // Random delay between 0 and 300ms
                    const randomDelay = Math.floor(Math.random() * 300);

                    setTimeout(performTap, randomDelay);
                }}

                performTap();
            }}

            if (element) {{
                tap(element, numPositionTap, tapCount, timeLimit );
            }}
            }}
        
            eventTouch({element}, {is_tap_random}, {num_position_tap}, {tap_count}, {time_limit});
            """
            if time_limit is not None:
                time_limit = time_limit * 1000
            # Tìm phần tử để thực hiện chạm
            element = await self.wait_for_selector(selector, page=target_page, timeout=timeout)
            await self.run_js(script, page=target_page)
            await self.sleep(delay)
            
        except Exception as e:
            print(f"Không tìm thấy element {selector} để touch. Error: {e}")
        
    async def type(self, selector: str, text: str, page: Optional[AsyncPage] = None, human_like: bool = True, delay: float = 0.3, timeout: int = 5000):
        """
        Type text into an element with human-like behavior
        Args:
            selector: Element selector
            text: Text to type
            delay: Fixed delay between keystrokes (if human_like is False)
            human_like: Whether to simulate human-like typing patterns
        """
        
        # Đảm bảo element tồn tại và có thể tương tác
        target_page: AsyncPage = page if page else self.page
        element = await target_page.query_selector(selector)
        await element.focus()

        if human_like:
            # Các khoảng delay khác nhau cho hành vi gõ người dùng
            delays = {
                'normal': (50, 200),  # Delay bình thường giữa các ký tự
                'pause': (200, 500),  # Pause ngẫu nhiên khi gõ
                'burst': (30, 100)    # Gõ nhanh cho các ký tự liên tiếp
            }

            # Xác suất cho các sự kiện đặc biệt
            special_events = {
                'pause': 0.1,     # Xác suất tạm dừng
                'burst': 0.2,     # Xác suất gõ nhanh
                'typo': 0.05      # Xác suất gõ sai
            }

            current_mode = 'normal'
            for i, char in enumerate(text):
                # Kiểm tra xem có thay đổi mode gõ không
                if random.random() < special_events['pause']:
                    current_mode = 'pause'
                elif random.random() < special_events['burst']:
                    current_mode = 'burst'
                else:
                    current_mode = 'normal'

                # Xử lý trường hợp gõ sai và sửa lại
                if random.random() < special_events['typo'] and char.isalnum():
                    # Gõ một ký tự sai
                    wrong_char = random.choice('abcdefghijklmnopqrstuvwxyz')
                    await target_page.keyboard.type(wrong_char)
                    await target_page.wait_for_timeout(random.randint(200, 400))
                    # Xóa ký tự sai
                    await target_page.keyboard.press('Backspace')
                    await target_page.wait_for_timeout(random.randint(200, 400))

                # Gõ ký tự đúng
                await target_page.keyboard.type(char)

                # Áp dụng delay theo mode hiện tại
                min_delay, max_delay = delays[current_mode]
                typing_delay = random.randint(min_delay, max_delay)
                await target_page.wait_for_timeout(typing_delay)

                # Thêm một số hành vi đặc biệt
                if char in '.!?,:' and i < len(text) - 1:
                    # Pause lâu hơn sau dấu câu
                    await target_page.wait_for_timeout(random.randint(400, 800))
                elif char == ' ':
                    # Pause ngắn sau khoảng trắng
                    await target_page.wait_for_timeout(random.randint(100, 300))

        else:
            # Gõ bình thường với delay cố định nếu không cần human-like
            await target_page.type(selector, text, delay=delay or 0)
            
    async def keyboards_press_multi(self, sequence: List[str], delay: float = 100):
        """
        Mô phỏng một chuỗi các phím được nhấn
        Args:
            sequence: List các phím cần nhấn (VD: ['Control', 'a', 'Delete'])
            delay: Độ trễ giữa các lần nhấn phím (milliseconds)
        """
        for key in sequence:
            await self.keyboard_press(key)
            await self.sleep(delay / 1000)
        
    async def fill(self, selector: str, value: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        """Ghi giá trị ngay lập tức vào một element"""
        target_page: AsyncPage = page if page else self.page
        await target_page.fill(selector, value, timeout=timeout)
        
    async def press(self, selector: str, key: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.press(selector, key, timeout=timeout)
        
    async def check(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.check(selector, timeout=timeout)
        
    async def uncheck(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.uncheck(selector, timeout=timeout)
        
    async def select_option(self, selector: str, value: Union[str, List[str]], page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.select_option(selector, value, timeout=timeout)
        
    async def scroll_to_element(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        """
        Scroll đến element
        Args:
            selector: Selector của element
            page: Optional specific page
        """
        target_page: AsyncPage = page if page else self.page
        element = await target_page.query_selector(selector)
        if element:
            await element.scroll_into_view_if_needed()

    async def scroll_by_amount(self, x: int = 0, y: int = 0, page: Optional[AsyncPage] = None):
        """
        Scroll theo khoảng cách x, y
        Args:
            x: Khoảng cách scroll ngang
            y: Khoảng cách scroll dọc
            page: Optional specific page
        """
        target_page: AsyncPage = page if page else self.page
        await target_page.evaluate(f"window.scrollBy({x}, {y})")

    # State
    async def wait_for_selector(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000, state: str = "visible"):
        target_page: AsyncPage = page if page else self.page
        return await target_page.wait_for_selector(selector, state=state, timeout=timeout)
    
    async def wait_for_load_state(self, page: Optional[AsyncPage] = None, state: Literal['domcontentloaded', 'load', 'networkidle'] = "load", timeout: int = 5000):
        try:
            target_page: AsyncPage = page if page else self.page
            options = {}
            if timeout:
                options['timeout'] = timeout
                
            await target_page.wait_for_load_state(state, **options)
            
        except Exception as e:
            raise Exception(f"Timeout waiting for page load state '{state}': {str(e)}")
        
    # Content
    async def get_text(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000) -> str:
        target_page: AsyncPage = page if page else self.page
        return await target_page.text_content(selector, timeout=timeout)
    
    async def get_attribute(self, selector: str, name: str, page: Optional[AsyncPage] = None, timeout: int = 5000) -> Optional[str]:
        target_page: AsyncPage = page if page else self.page
        return await target_page.get_attribute(selector, name, timeout=timeout)
    
    async def get_inner_html(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000) -> str:
        target_page: AsyncPage = page if page else self.page
        return await target_page.inner_html(selector, timeout=timeout)

    # DOM
    async def element_exists(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000) -> bool:
        """Kiểm tra xem phần tử có tồn tại hay không với thời gian chờ."""
        try:
            target_page: AsyncPage = page if page else self.page
            await self.wait_for_selector(selector, page=target_page, timeout=timeout)
            return True
        except:
            return False

    async def count_elements(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000) -> int:
        try:
            target_page: AsyncPage = page if page else self.page
            try:
                await self.wait_for_selector(selector, page=target_page, timeout=timeout)
            except Exception:
                return 0
                    
            elements = await target_page.query_selector_all(selector)
            return len(elements)
        
        except Exception as e:
            raise Exception(f"Error counting elements with selector '{selector}': {str(e)}")
        
    async def download_image_from_element(self, selector: str, save_path: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        """
        Tải ảnh từ src của element
        Args:
            selector: Selector của element chứa ảnh
            save_path: Đường dẫn lưu ảnh
            page: Optional specific page
        """
        target_page: AsyncPage = page if page else self.page
        
        # Lấy src của ảnh
        element = await target_page.query_selector(selector)
        if not element:
            raise Exception(f"Image element not found: {selector}")
            
        src = await element.get_attribute('src')
        if not src:
            raise Exception(f"No src attribute found for element: {selector}")
        
        # Tải ảnh
        response = await target_page.request.get(src)
        image_data = await response.body()
        
        # Lưu ảnh
        with open(save_path, 'wb') as f:
            f.write(image_data)

    async def wait_for_event(self, event: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        """
        Wait for a specific event to occur
        Args:
            event: Event name to wait for
            timeout: Maximum time to wait
        """
        target_page: AsyncPage = page if page else self.page
        await target_page.wait_for_event(event, timeout=timeout)
    
    async def run_js(self, expression: str, page: Optional[AsyncPage] = None) -> Any:
        # Hàm này chỉ chạy js bình thường nếu có kết quả thì trả kết quả về như chuỗi, số hay dữ liệu gì đó
        target_page: AsyncPage = page if page else self.page
        return await target_page.evaluate(expression)
    
    async def run_js_2(self, expression: str, page: Optional[AsyncPage] = None) -> Any:
        # Hàm này trả về element và có thể thực hiện thao tác trên element đó luôn
        # Ví dụ 2: Lấy DOM element 
        # element_handle = await api.run_js_2('document.querySelector("button.submit")')  
        # Trả về JSHandle tham chiếu đến button element

        # Bạn có thể tiếp tục tương tác với JSHandle:
        # await element_handle.click()
        
        target_page: AsyncPage = page if page else self.page
        return await target_page.evaluate_handle(expression)
    
    async def copy_to_clipboard(self, text: str, page: Optional[AsyncPage] = None):
        """
        Copy nội dung vào clipboard
        Args:
            text: Nội dung cần copy
            page: Optional specific page
        """
        target_page: AsyncPage = page if page else self.page
        await target_page.evaluate(f"""
            navigator.clipboard.writeText('{text}').catch(err => {{
                // Fallback for older browsers
                const textarea = document.createElement('textarea');
                textarea.value = '{text}';
                document.body.appendChild(textarea);
                textarea.select();
                document.execCommand('copy');
                document.body.removeChild(textarea);
            }});
        """)

    async def paste_from_clipboard(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        """
        Paste nội dung từ clipboard vào element
        Args:
            selector: Selector của element
            page: Optional specific page
        """
        target_page: AsyncPage = page if page else self.page
        
        # Focus vào element
        await target_page.focus(selector, timeout=timeout)
        
        # Paste using keyboard shortcut
        if await target_page.evaluate('navigator.platform').lower().startswith('mac'):
            await target_page.keyboard.press('Meta+V')
        else:
            await target_page.keyboard.press('Control+V')
        
    async def connect_to_iframe_by_xpath(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000) -> Optional[AsyncPage]:
        """Switch context to an iframe"""
        try:
            # Đợi iframe xuất hiện
            target_page: AsyncPage = page if page else self.page
            await self.wait_for_selector(selector, page=target_page, timeout=timeout)
            
            # Lấy frame object
            return await target_page.frame_locator(selector).frame_locator("iframe").first
        except Exception as e:
            raise Exception(f"Failed to switch to iframe: {str(e)}")
    
    async def connect_to_iframe_by_name(self, name: str, page: Optional[AsyncPage] = None) -> Optional[AsyncPage]:
        """Lấy frame theo tên"""
        target_page: AsyncPage = page if page else self.page
        return await target_page.frame(name)
    
    async def connect_to_extension(self, id: str) -> Optional[AsyncPage]:
        """Switch context to an extension"""
        try:
            pages = await self.get_all_pages()
            for page in pages:
                if f"chrome-extension://{id}" in page.url:
                    await page.bring_to_front()
                    return page
            return None
        except Exception as e:
            raise Exception(f"Failed to switch to extension: {str(e)}")
    
    async def get_all_iframes(self, page: Optional[AsyncPage] = None) -> List:
        """Lấy danh sách tất cả frames trong trang"""
        target_page: AsyncPage = page if page else self.page
        return await target_page.frames
    
    async def connect_to_main_frame(self, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        return await target_page.main_frame

    # File handling
    async def upload_file(self, selector: str, file_path: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.set_input_files(selector, file_path, timeout=timeout)

    # Screenshots
    async def screenshot(self, path: str = None, page: Optional[AsyncPage] = None, full_page: bool = False):
        target_page: AsyncPage = page if page else self.page
        return await target_page.screenshot(path=path, full_page=full_page)
    
    async def screenshot_element(self, selector: str, path: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        element = await target_page.query_selector(selector)
        await element.screenshot(path=path)

    # Cookies
    async def add_cookies(self, cookies: List[Dict]):
        await self.context.add_cookies(cookies)
        
    async def delete_cookie(self, name: str, domain: str = None):
        """Delete a specific cookie by name and optionally domain"""
        cookies = await self.get_cookies()
        filtered_cookies = [c for c in cookies if c['name'] != name or (domain and c['domain'] != domain)]
        await self.context.clear_cookies()
        await self.context.add_cookies(filtered_cookies)
    
    async def clear_cookies(self):
        await self.context.clear_cookies()
    
    async def get_cookies(self, key: str = None, page: Optional[AsyncPage] = None) -> List[Dict]:
        """Get cookies from current page. If key is specified, return only cookies matching that key."""
        target_page: AsyncPage = page if page else self.page
        # Lấy URL của trang hiện tại
        current_url = await target_page.url

        # Parse domain từ URL hiện tại
        current_domain = urlparse(current_url).netloc

        # Lấy tất cả cookies từ context
        all_cookies = await self.context.cookies()

        # Lọc cookies chỉ của domain hiện tại
        current_page_cookies = [
            cookie for cookie in all_cookies 
            if current_domain in cookie.get('domain', '')
        ]

        # Nếu có key được chỉ định, lọc theo key
        if key:
            return [
                cookie for cookie in current_page_cookies 
                if cookie.get('name') == key
            ]

        # Nếu không có key, trả về tất cả cookies của trang hiện tại
        return current_page_cookies
            
    # Advanced Navigation
    async def wait_for_load_page_done(self, url: str = None, page: Optional[AsyncPage] = None, wait_until: str = "load", timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        return await target_page.wait_for_navigation(url=url, wait_until=wait_until, timeout=timeout)
    
    async def wait_for_request(self, url: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        return await target_page.wait_for_request(url, timeout=timeout)
    
    async def get_request_header(self, url: str, header_key: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        """Chờ một request có URL chỉ định và lấy giá trị của header chỉ định."""
        target_page: AsyncPage = page if page else self.page
        request = await target_page.wait_for_request(url, timeout=timeout)
        return await request.headers.get(header_key, None)
    
    async def wait_for_response(self, url: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        return await target_page.wait_for_response(url, timeout=timeout).text()

    # Advanced Interaction
    async def drag_and_drop(self, source: str, target: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.drag_and_drop(source, target, timeout=timeout)
    
    async def drag_and_drop_by_coordinates(self, source_selector: str, x: int, y: int, page: Optional[AsyncPage] = None):
        """Drag element to specific coordinates"""
        target_page: AsyncPage = page if page else self.page
        source = await target_page.query_selector(source_selector)
        await source.drag_to(x=x, y=y)
    
    async def focus(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.focus(selector, timeout=timeout)
    
    async def tap(self, selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        target_page: AsyncPage = page if page else self.page
        await target_page.tap(selector, timeout=timeout)

    # Keyboard and Mouse
    async def keyboard_down(self, key: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.keyboard.down(key)
    
    async def keyboard_up(self, key: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.keyboard.up(key)
    
    async def keyboard_press(self, key: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.keyboard.press(key)
    
    async def keyboard_type(self, text: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.keyboard.type(text)
    
    async def mouse_move(self, x: int, y: int, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.mouse.move(x, y)
    
    async def mouse_down(self, button: Literal['left', 'middle', 'right'] = "left", page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.mouse.down(button=button)
    
    async def mouse_up(self, button: Literal['left', 'middle', 'right'] = "left", page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.mouse.up(button=button)
    
    async def mouse_click(self, x: int, y: int, button: Literal['left', 'middle', 'right'] = "left", page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.mouse.click(x, y, button=button)

    # Network Interception
    async def set_request_interception(self, enabled: bool, page: Optional[AsyncPage] = None):
        """Enable or disable request interception for network modifications"""
        target_page: AsyncPage = page if page else self.page
        await target_page.set_request_interception(enabled)
    
    async def add_request_handler(self, url_pattern: str, handler: Callable):
        """Add a custom handler for intercepted network requests matching the pattern"""
        await self.route(url_pattern, handler)
    
    async def set_request_blocking(self, patterns: Union[str, List[str]], page: Optional[AsyncPage] = None):
        """
        Block network requests matching the specified URL pattern(s)
        Args:
            patterns: Single URL string or list of URL patterns to block
            page: Optional specific page to apply blocking, defaults to current page
        """
        target_page: AsyncPage = page if page else self.page
        
        async def block_handler(route):
            await route.abort()
        
        # Convert single string pattern to list
        if isinstance(patterns, str):
            patterns = [patterns]
            
        # Apply blocking for each pattern
        for pattern in patterns:
            await target_page.route(pattern, block_handler)

    async def mock_api_response(self, url_pattern: str, response_data: Dict):
        """Mock API responses matching URL pattern"""
        async def handle_route(route):
            await route.fulfill(json=response_data)
        await self.route(url_pattern, handle_route)
    
    async def unroute(self, url: str, handler: Optional[Callable] = None, page: Optional[AsyncPage] = None):
        """Dùng để bỏ tất cả thao tác đã cài với 1 request nào đó ví dụ chặn hay làm giả response, Nếu không truyền handler, nó sẽ bỏ tất cả route liên quan đến url."""
        target_page: AsyncPage = page if page else self.page
        await target_page.unroute(url, handler)
    
    async def set_offline_mode(self, offline: bool):
        """Dùng để chuyển trạng thái offline/online cho trình duyệt"""
        await self.context.set_offline(offline)
    
    async def set_geolocation(self, latitude: float, longitude: float):
        """Dùng để thay đổi vị trí địa lý của trình duyệt"""
        await self.context.set_geolocation({"latitude": latitude, "longitude": longitude})
    
    async def set_permissions(self, permissions: List[str]):
        """Dùng để cấp quyền truy cập vào các tính năng như camera, microphone, vị trí GPS, v.v."""
        await self.context.grant_permissions(permissions)

    # Storage
    async def local_storage_get_item(self, key: str, page: Optional[AsyncPage] = None) -> Optional[str]:
        target_page: AsyncPage = page if page else self.page
        return await target_page.evaluate(f'window.localStorage.getItem("{key}")')
    
    async def local_storage_set_item(self, key: str, value: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.evaluate(f'window.localStorage.setItem("{key}", "{value}")')
    
    async def local_storage_remove_item(self, key: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.evaluate(f'window.localStorage.removeItem("{key}")')
    
    async def local_storage_clear(self, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.evaluate('window.localStorage.clear()')
    
    async def session_storage_get_item(self, key: str, page: Optional[AsyncPage] = None) -> Optional[str]:
        target_page: AsyncPage = page if page else self.page
        return await target_page.evaluate(f'window.sessionStorage.getItem("{key}")')
    
    async def session_storage_set_item(self, key: str, value: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.evaluate(f'window.sessionStorage.setItem("{key}", "{value}")')

    # Video Recording
    async def start_video_recording(self, path: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.video.start(path=path)
    
    async def stop_video_recording(self, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.video.stop()

    # WebSocket
    async def wait_for_websocket(self, url: str, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        return await target_page.wait_for_websocket(url)
    
    async def on_websocket(self, callback: Callable, page: Optional[AsyncPage] = None):
        target_page: AsyncPage = page if page else self.page
        await target_page.on("websocket", callback)
        
    # Form Handling
    async def handle_single_file_upload(self, folder_path: str, file_name: str, page: Optional[AsyncPage] = None):
        """
        Xử lý upload một file duy nhất khi file chooser xuất hiện
        Args:
            folder_path: Đường dẫn đến thư mục chứa file
            file_name: Tên file cần upload
            page: Optional specific page to handle file chooser
        """
        target_page: AsyncPage = page if page else self.page
        
        file_path = os.path.join(folder_path, file_name)
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
        
        async def file_chooser_handler(file_chooser):
            await file_chooser.set_files(file_path)
            
        await target_page.on("filechooser", file_chooser_handler)
        
    async def handle_multiple_files_upload(self, folder_path: str, file_names: List[str], page: Optional[AsyncPage] = None):
        """
        Xử lý upload nhiều file khi file chooser xuất hiện
        Args:
            folder_path: Đường dẫn đến thư mục chứa các file
            file_names: List tên các file cần upload
            page: Optional specific page to handle file chooser
        """
        target_page: AsyncPage = page if page else self.page
        
        # Tạo list đường dẫn đầy đủ cho các file
        file_paths = []
        for file_name in file_names:
            file_path = os.path.join(folder_path, file_name)
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"File not found: {file_path}")
            file_paths.append(file_path)
        
        async def file_chooser_handler(file_chooser):
            await file_chooser.set_files(file_paths)
            
        await target_page.on("filechooser", file_chooser_handler)

    # Resource Optimization
    async def enable_request_compression(self):
        """Enable compression for network requests"""
        async def compress_request(route):
            request = route.request
            if request.resource_type in ['document', 'script', 'stylesheet']:
                headers = request.headers
                headers['Accept-Encoding'] = 'gzip, deflate, br'
                await route.continue_(headers=headers)
            else:
                await route.continue_()
        await self.route("**/*", compress_request)
        
    async def get_shadow_element(self, host_selector: str, shadow_selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000) -> ElementHandle:
        """
        Lấy phần tử trong Shadow DOM
        Args:
            host_selector: Selector của host element chứa shadow root
            shadow_selector: Selector của element trong shadow DOM
        Returns:
            ElementHandle của phần tử trong shadow DOM
        """
        target_page: AsyncPage = page if page else self.page
        
        # Cách tiếp cận mới: sử dụng cú pháp shadow selector của Playwright
        # Format: hostSelector >> shadowSelector
        combined_selector = f"{host_selector} >> {shadow_selector}"
        
        try:
            # Chờ element xuất hiện với timeout mặc định
            element = await target_page.wait_for_selector(combined_selector, timeout=timeout)
            return element
        except Exception as e:
            raise Exception(f"Shadow DOM element not found: {combined_selector}. Error: {str(e)}")

    async def click_shadow_element(self, host_selector: str, shadow_selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        """Click vào phần tử trong Shadow DOM"""
        target_page: AsyncPage = page if page else self.page
        combined_selector = f"{host_selector} >> {shadow_selector}"
        
        try:
            await target_page.click(combined_selector, timeout=timeout)
        except Exception as e:
            raise Exception(f"Failed to click shadow element: {combined_selector}. Error: {str(e)}")

    async def fill_shadow_element(self, host_selector: str, shadow_selector: str, value: str, page: Optional[AsyncPage] = None, timeout: int = 5000):
        """Điền giá trị vào input trong Shadow DOM"""
        target_page: AsyncPage = page if page else self.page
        combined_selector = f"{host_selector} >> {shadow_selector}"
        
        try:
            await target_page.fill(combined_selector, value, timeout=timeout)
        except Exception as e:
            raise Exception(f"Failed to fill shadow element: {combined_selector}. Error: {str(e)}")

    async def get_shadow_text(self, host_selector: str, shadow_selector: str, page: Optional[AsyncPage] = None, timeout: int = 5000) -> str:
        """Lấy text của phần tử trong Shadow DOM"""
        target_page: AsyncPage = page if page else self.page
        combined_selector = f"{host_selector} >> {shadow_selector}"
        
        try:
            return await target_page.text_content(combined_selector, timeout=timeout)
        except Exception as e:
            raise Exception(f"Failed to get text from shadow element: {combined_selector}. Error: {str(e)}")

    async def wait_for_shadow_element(self, host_selector: str, shadow_selector: str, 
                                    state: str = "visible", timeout: int = 5000, page: Optional[AsyncPage] = None):
        """
        Đợi phần tử trong Shadow DOM xuất hiện/ẩn đi
        Args:
            host_selector: Selector của host element
            shadow_selector: Selector của element trong shadow DOM
            state: 'visible', 'hidden', 'attached', 'detached'
            timeout: Thời gian đợi tối đa (ms)
            page: Optional specific page
        """
        target_page: AsyncPage = page if page else self.page
        combined_selector = f"{host_selector} >> {shadow_selector}"
        
        options = {"state": state}
        if timeout:
            options["timeout"] = timeout
            
        try:
            await target_page.wait_for_selector(combined_selector, **options)
        except Exception as e:
            raise Exception(f"Timeout waiting for shadow element: {combined_selector} with state '{state}'. Error: {str(e)}")

    async def get_shadow_attribute(self, host_selector: str, shadow_selector: str, attribute: str, page: Optional[AsyncPage] = None, timeout: int = 5000) -> str:
        """
        Lấy giá trị thuộc tính của phần tử trong Shadow DOM
        Args:
            host_selector: Selector của host element
            shadow_selector: Selector của element trong shadow DOM
            attribute: Tên thuộc tính cần lấy
            page: Optional specific page
        Returns:
            Giá trị của thuộc tính
        """
        target_page: AsyncPage = page if page else self.page
        combined_selector = f"{host_selector} >> {shadow_selector}"
        
        try:
            return await target_page.get_attribute(combined_selector, attribute, timeout=timeout)
        except Exception as e:
            raise Exception(f"Failed to get attribute '{attribute}' from shadow element: {combined_selector}. Error: {str(e)}")
    
    # Advanced Navigation
    async def wait_for_url_change(self, current_url: str, page: Optional[AsyncPage] = None, timeout: int = 30000):
        """Wait for URL to change from current value"""
        target_page: AsyncPage = page if page else self.page
        await target_page.wait_for_function(
            f'window.location.href !== "{current_url}"',
            timeout=timeout
        )

    # Dynamic Content Handling
    async def wait_for_text_content(self, selector: str, text: str, page: Optional[AsyncPage] = None, timeout: int = 30000):
        """Wait for element to contain specific text"""
        target_page: AsyncPage = page if page else self.page
        await target_page.wait_for_function(
            f'document.querySelector("{selector}").textContent.includes("{text}")',
            timeout=timeout
        )