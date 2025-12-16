async function loadAllWordsAndSignal() {
    let clickCount = 0;

    // Global flags for communication between the browser
    // and the scraper script
    window.duolingoLoaderDone = false;
    window.duolingoAllWordsLoaded = false;
    window.duolingoTotalWords = 0;
    window.duolingoLoadedWords = 0;

    const root = document.getElementById("root");
    const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

    const findTotalWords = () => {
        // Selects the h2 containing the total words text
        // It's immediately below the horizontal rule
        const totalWordsElement = root.querySelector("hr + section h2");
        if (totalWordsElement) {
            const match = totalWordsElement.textContent.match(/(\d+)\s*words/);
            return match ? parseInt(match[1]) : 0;
        }
        return 0;
    };

    const getLoadedWordsCount = () => {
        // Selects all the h3 elements inside the list items
        return root.querySelectorAll("hr + section ul li h3").length;
    };

    const findLoadMoreButton = () => {
        // SELECTOR: Targets the <li> element with role='button'
        // We look for a button within the vocabulary section
        const section = root.querySelector("hr + section");
        if (section) {
            const selector = "li[role='button']";
            const buttons = section.querySelectorAll(selector);
            const buttonText = "Load more";
            for (const button of buttons) {
                if (button.textContent.includes(buttonText)) {
                    return button;
                }
            }
        }
        return null;
    };

    const totalWords = findTotalWords();
    window.duolingoTotalWords = totalWords;

    let loadedWords = getLoadedWordsCount();
    window.duolingoLoadedWords = loadedWords;

    if (totalWords === 0) {
        console.warn("Could not find the total word count. Stopping loading process.");
        window.duolingoLoaderDone = true;
        return 0;
    }

    console.log(`Total words to load: ${totalWords}`);
    console.log(`Initially loaded words: ${loadedWords}`);
    console.log("Starting automated vocabulary loading...");

    const MAX_WAIT_FOR_LOAD = 15000; // 15 seconds max wait for new content
    const POLL_INTERVAL = 500; // 0.5 second poll interval

    while (loadedWords < totalWords) {
        const loadButton = findLoadMoreButton();

        if (loadButton) {
            const previousWordsCount = loadedWords;

            // 1. Click the button
            loadButton.click();
            clickCount++;

            let waitedTime = 0;
            let success = false;

            // 2. Wait until loaded words count increases or timeout
            while (waitedTime < MAX_WAIT_FOR_LOAD) {
                await delay(POLL_INTERVAL);
                waitedTime += POLL_INTERVAL;

                // Re-calculate loaded words
                loadedWords = getLoadedWordsCount();
                window.duolingoLoadedWords = loadedWords;

                if (loadedWords > previousWordsCount) {
                    console.log(`New content loaded after ${waitedTime}ms. Loaded: ${loadedWords}/${totalWords}`);
                    success = true;
                    break;
                }
            }
            
            // 3. Scroll to the bottom to trigger potential lazy-loading
            window.scrollTo(0, document.body.scrollHeight);

            if (!success) {
                console.warn(
                    `Timeout after ${MAX_WAIT_FOR_LOAD}ms waiting for new words. Loaded words count did not increase from ${previousWordsCount}.`
                );
                // Try to click one more time if the button is still visible, but break the loop on the next iteration
                // Let the next iteration of the while loop check for the button again.
            }

            console.log(
                `Clicked 'Load more' button (${clickCount} times). Current loaded words: ${loadedWords}`
            );

            // A short delay after successful load/scroll before checking for the button again
            await delay(1000); 

        } else {
            // Stop condition: Button not found
            console.log(" 'Load more' button not found.");
            break; // Exit the loop
        }
    }

    // Final check and signaling
    loadedWords = getLoadedWordsCount();
    window.duolingoLoadedWords = loadedWords;
    
    console.log(`Vocabulary items loaded: ${loadedWords}/${totalWords}`);

    if (loadedWords < totalWords) {
        console.warn(`Warning: Not all words were loaded (${loadedWords} of ${totalWords}).`);
    } else {
        console.log("All words loaded successfully.");
    }
    
    // Set global flags
    window.duolingoAllWordsLoaded = (loadedWords >= totalWords);
    window.duolingoLoaderDone = true;

    return clickCount;
}

// Execute the function immediately
loadAllWordsAndSignal();