import time
import csv
import argparse
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from typing import Optional

# Configuration
WORDS_URL = "https://www.duolingo.com/practice-hub/words"
LOGIN_URL = "https://www.duolingo.com/log-in"
OUTPUT_CSV_FILE = "duolingo_vocab.csv"
OUTPUT_HTML_FILE = "duolingo_full_page.html"

# --- The JavaScript Logic  ------------------------------------------------
# This script is injected into the browser to automate clicking "Load More"
try:
    with open("word-loader.js", encoding='utf-8') as f:
        JS_LOADER_SCRIPT = f.read()
except FileNotFoundError:
    print(
        "FATAL ERROR: 'word-loader.js' not found. Please ensure it's in the \
            same directory."
    )
    JS_LOADER_SCRIPT = ""
# --------------------------------------------------------------------------


def parse_arguments():
    """Parses command line arguments."""
    parser = argparse.ArgumentParser(
        description="Duolingo Vocabulary Scraper using Selenium.",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        '--experimental-headless-mode',
        action='store_true',
        help='Run Chrome in headless mode (without a visible browser GUI).\n'
             'Requires --username and --password for automated login.\n'
             'this flag **does not work**, sorry! I am working on it.'
    )
    parser.add_argument(
        '--username',
        type=str,
        default=None,
        help='Duolingo username for automated login (always paired with --password).'
    )
    parser.add_argument(
        '--password',
        type=str,
        default=None,
        help='Duolingo password for automated login (always paired with --username).'
    )
    return parser.parse_args()


def login_duolingo_auto(driver: webdriver.Chrome, username: str, password: str):
    """Automates login when running in headless mode or when credentials are provided."""

    # Define CSS Selectors
    USERNAME_SELECTOR = 'input[data-test="email-input"]'
    PASSWORD_SELECTOR = 'input[data-test="password-input"]'
    # LOGIN_BUTTON_SELECTOR = 'button[data-test="register-button"]'
    # HOME_NAV_SELECTOR = 'a[data-test="home-nav"]'
    # COURSES_MENU_SELECTOR = 'div[data-test="courses-menu"]'
    PRACTICE_HUB_SELECTOR = 'a[href="/practice-hub"]'

    print("Attempting automated login...")
    try:

        print("Waiting for login form to load...")
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, USERNAME_SELECTOR))
        )

        print("Finding username and password fields...")
        username_field = driver.find_element(By.CSS_SELECTOR, USERNAME_SELECTOR)
        password_field = driver.find_element(By.CSS_SELECTOR, PASSWORD_SELECTOR)
        
        print("Filling in username and password...")
        username_field.send_keys(username)
        password_field.send_keys(password + "\n")  # '\n' to simulate Enter key
        print("Username and password fields filled.")

        # Find and click the login button
        # login_button = driver.find_element(By.CSS_SELECTOR, LOGIN_BUTTON_SELECTOR)
        # login_button.click()
        # print("Login button clicked. Waiting for dashboard...")
        print("Submitted login form. Waiting for dashboard...")

        # Wait for successful login (e.g., check for a common dashboard element)
        # Using an element on the page that appears post-login
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, PRACTICE_HUB_SELECTOR))
        )
        print("Automated login successful!")
        return True

    except Exception as e:
        print(f"Automated login FAILED: {e}")
        return False


def scrape_words_selenium(headless: bool, username: Optional[str], password: Optional[str]):
    """Main function to set up the browser and scrape the data."""
    if not JS_LOADER_SCRIPT:
        return # word-loader.js not found

    # 1. Setup Chrome Driver
    options = webdriver.ChromeOptions()
    if headless:
        options.add_argument("--headless")
        print("Running in **HEADLESS** mode.")
    
    # Common options, needed for the headless mode to function properly
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    
    print("Attempting to launch Chrome Browser...")
    try:
        # Use ChromeDriverManager to automatically handle driver installation
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    except Exception as e:
        print(f"ERROR: Failed to initialize Chrome driver: {e}")
        print("ACTION: Ensure you have Chrome installed and updated.")
        return

    try:
        # 2. Handle Login
        print(f"Navigating to Login Page: {LOGIN_URL}")
        driver.get(LOGIN_URL)
        
        logged_in = False
        
        if headless and username and password:
            logged_in = login_duolingo_auto(driver, username, password)
            if not logged_in:
                print("FATAL: Automated login failed. Cannot proceed in headless mode.")
                return
            
        elif username and password:
            logged_in = login_duolingo_auto(driver, username, password)
            if not logged_in:
                print("FATAL: Automated login failed with provided credentials.")
                return
        
        elif not headless:
            print("\n" + "="*70)
            print("ACTION REQUIRED: Please log in to Duolingo in the opened browser window.")
            print("Once logged in and seeing your dashboard,")
            input("PRESS ENTER HERE TO CONTINUE SCRAPING...") 
            print("="*70 + "\n")
            logged_in = True # Assume user logged in manually

        else: # Headless but missing credentials
            print("INFO: Cannot perform automated login. Credentials not provided.")
            print("ACTION: Please run without --headless or provide --username and --password.")
            return

        # Check for successful login before continuing
        if not logged_in:
            print("ERROR: Login was not successfully completed.")
            return

        # 3. Go to the Vocabulary Page
        print(f"Navigating to Words List Page: {WORDS_URL}")
        driver.get(WORDS_URL)

        # 4. Wait for the initial page elements to load
        try:
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.ID, "root"))
            )
            print("Vocabulary Hub page content detected.")
        except Exception as e:
            print(f"ERROR: Vocabulary page did not load within the timeout. Check site structure. {e}")
            return

        # 5. Inject and Execute the JavaScript Loader
        print("Executing JavaScript loader script to load all words...")
        driver.execute_script(JS_LOADER_SCRIPT)
        
        # 6. Polling loop: Wait for JS to signal completion
        timeout = 420  # Max wait time (7 minutes) for script completion
        progress_update_frequency = 12 # in seconds
        start_time = time.time()
        
        print(f"Polling for JavaScript completion flag (Max {timeout}s)...")
        
        while time.time() - start_time < timeout:
            # Check the global flag set by the JS script
            is_done = driver.execute_script('return window.duolingoLoaderDone;')
            if is_done:
                # Retrieve final status flags/counts
                all_words_loaded = driver.execute_script('return window.duolingoAllWordsLoaded;')
                total_words = driver.execute_script('return window.duolingoTotalWords;')
                loaded_words = driver.execute_script('return window.duolingoLoadedWords;')
                
                print(f"JavaScript loader finished in {int(time.time() - start_time)}s.")

                if all_words_loaded:
                    print(f"SUCCESS: JavaScript confirmed all {total_words} words are loaded.")
                else:
                    print(f"WARNING: Script finished but only loaded {loaded_words} of {total_words} words.")
                break
            
            # Print a progress update while waiting
            if int(time.time() - start_time) % progress_update_frequency == 0:
                 loaded_count = driver.execute_script('return window.duolingoLoadedWords;')
                 total_count = driver.execute_script('return window.duolingoTotalWords;')
                 if loaded_count and total_count:
                    print(f"--- PROGRESS: {int(time.time() - start_time)}s elapsed. Currently loaded {loaded_count} of {total_count} words. ---")
            
            time.sleep(3) # Wait before checking again
        
        else:
            print(f"WARNING: Timed out after {timeout}s waiting for the JavaScript loader to complete.")
            print("Proceeding with the currently loaded content.")

        # 7. Get the Fully Rendered HTML Source
        print("Retrieving final page source...")
        page_source = driver.page_source

    finally:
        # Close the browser
        print("Closing browser.")
        driver.quit()

    # 8. Save Raw HTML (for debugging/verification)
    if page_source:
        try:
            with open(OUTPUT_HTML_FILE, 'w', encoding='utf-8') as f:
                f.write(page_source)
            print(f"Saved complete HTML source to {OUTPUT_HTML_FILE}")
        except IOError as e:
            print(f"ERROR: Error writing raw HTML: {e}")

    # 9. Parse with BeautifulSoup and Save CSV
    print("Starting HTML parsing and data extraction...")
    if not page_source:
        print("ERROR: No page source available to parse.")
        return

    soup = BeautifulSoup(page_source, 'html.parser')
    vocab_list = []
    
    # Extract words and translations
    root = soup.find('div', id='root')
    if root:
        # Look for the section containing the vocabulary list after an <hr> tag
        hr = root.find('hr') 
        section = hr.find_next_sibling('section') if hr else None
        
        if section:
            # The list of words is normally within a <ul>
            ul = section.find('ul')
            if ul:
                # Each list item <li> contains the word and translation
                items = ul.find_all('li')
                for item in items:
                    # Filter out the 'Load more' button li, which has role='button'
                    if item.get('role') == 'button':
                        continue 
                        
                    word_tag = item.find('h3')
                    translation_tag = item.find('p')
                    
                    if word_tag and translation_tag:
                        word = word_tag.get_text(strip=True)
                        translation = translation_tag.get_text(strip=True)
                        vocab_list.append((word, translation))
        else:
             print("ERROR: Could not find the vocabulary section after the <hr> tag.")

    if vocab_list:
        print(f"Successfully extracted {len(vocab_list)} word/translation pairs.")
        try:
            with open(OUTPUT_CSV_FILE, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['Word', 'Translation'])
                writer.writerows(vocab_list)
            print(f"SUCCESS: Saved final vocabulary list to {OUTPUT_CSV_FILE}")
        except IOError as e:
            print(f"ERROR: Error writing CSV file: {e}")
    else:
        print("WARNING: No words extracted. Check the saved HTML file for potential content/structure changes.")

if __name__ == "__main__":
    args = parse_arguments()
    
    # Enforce logic for headless mode with credentials
    if args.headless and (not args.username or not args.password):
        print("\n" + "="*70)
        print("FATAL: Headless mode requires both --username and --password for automated login.")
        print("If you want to log in manually, remove the --headless flag.")
        print("="*70 + "\n")
    else:
        scrape_words_selenium(args.headless, args.username, args.password)