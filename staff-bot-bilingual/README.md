# Staff Task Manager — Screenshot-only cloud edition

## Railway (runs without your Mac)
1. Create a bot at https://t.me/BotFather using /newbot. Keep its token private.
2. Extract this ZIP and upload its contents to a new private GitHub repository. Dockerfile and bot.py must be at the repository root. Do not upload any configuration or staff database containing private data.
3. At https://railway.com create a project and deploy the GitHub repository. In the service Variables add BOT_TOKEN with your token. Attach a persistent volume to the service at /data. Deploy the staged changes. Keep one replica, disable serverless/sleep if enabled, and use a plan that supports continuous operation. No public domain or HTTP health check is required.
4. In deployment logs find the private /admin command. Open your bot in Telegram, tap Start, and send that command to activate your account. Never share this command or your bot token.
5. Tap Invite staff and send the private invitation link to your staff. They tap Start and may use /name Their Name.
6. Tap New task and type your instructions. All active staff receive the task. Each staff member taps Submit screenshot and sends one image as a Telegram photo (not a file). That marks their task done and forwards the screenshot and completion details to you.
7. Tap Reports to see who is done or pending; use Remind pending to send reminders manually. /proof TASK_ID STAFF_ID retrieves evidence. /staff lists staff IDs. /remove ID disables a staff account. /rotateinvite resets the invitation link.

## Important
- This is a fresh deployment unless you securely migrate your old staff.sqlite3 into the mounted volume while both processes are stopped. Never run both the Mac bot and cloud bot with the same token.
- All new tasks require one screenshot; no Facebook verification or AI. Completion is recorded on submission, not manager approval. Staff may submit a photo that is not a valid screenshot; manager checks evidence if necessary. Share only where group rules permit it.
- Completion times are Cambodia time. Screenshots are Telegram-hosted and stored as file IDs in the persistent SQLite database; back up the volume securely. Inform staff of the data collected; crop private content from screenshots.
- Railway hosting may cost money. See https://railway.com/pricing. The bot has no AI/API subscription requirement other than hosting.
- For local Mac use, install Python 3, open Terminal in this folder and run python3 bot.py. No additional Python dependencies. 
- Live Telegram and Railway deployment require your own accounts and token. Not live tested. If a notification fails, reports still retain the saved completion status and the manager can retrieve proof using /proof.

## Language / ភាសា
Khmer is the default for every manager and staff member. Tap 🌐 ភាសា / Language (or send /language) to select Khmer or English independently. The choice is saved in the existing database, including after restarts. Task descriptions and staff names are kept exactly as entered; they are not automatically translated. Telegram slash commands remain in English.

## របៀបប្រើប្រាស់
1. អ្នកគ្រប់គ្រងចុច «អញ្ជើញបុគ្គលិក» ហើយផ្ញើតំណទៅបុគ្គលិក។
2. បុគ្គលិកបើកតំណ រួចចុច Start។
3. អ្នកគ្រប់គ្រងចុច «បង្កើតកិច្ចការ» និងវាយបញ្ចូលការណែនាំ។
4. បុគ្គលិកចុច «ផ្ញើរូបថតអេក្រង់» រួចផ្ញើរូបភាពក្នុង Telegram។
5. អ្នកគ្រប់គ្រងនឹងទទួលបានដំណឹង និងរូបថតអេក្រង់ ហើយអាចចុច «របាយការណ៍» ដើម្បីមើលអ្នកបានបញ្ចប់ និងអ្នកមិនទាន់បញ្ចប់។
6. ចុច «ភាសា» ដើម្បីជ្រើសរើសភាសាខ្មែរ ឬអង់គ្លេស។

## Upgrading from V2
Replace the repository files with this edition, keeping the same BOT_TOKEN and persistent volume. Redeploy only one instance. The database schema is unchanged; no reset or re-registration is necessary. Existing menus in old Telegram messages retain their old labels; send /menu for the new menu.
