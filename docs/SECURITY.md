# 安全與授權模型

這是在使用者自己電腦上跑的工具，沒有伺服器、帳號、資料庫，也不處理個資。照下面的輕重判斷就好，不需要替它加登入、加密或沙箱。

## 真正要守住的

**第三方音檔不外流。** Mixkit 的音樂與音效不可單獨轉散布，`audio/raw/`、`audio/sfx/` 與所有 mp3、wav 都不能進公開 repo、範本或素材包。`.gitignore` 已排除，不要用 `git add -f` 繞過。

**客戶素材不外流。** 使用者的 Logo、吉祥物、未公開文案留在他們的專案資料夾。這個 repo 只放佔位圖，issue、範例和測試也不放客戶素材。

**授權紀錄要真實。** `LICENSES.md` 只寫實際用到、實際查過的素材。查不到授權就換素材，不要填推測值。

**不繞過網站的限制。** 遇到登入、Captcha、Cloudflare 或 403 就放棄那個來源。

## 會連到哪裡

`fetch_mixkit.py` 連 mixkit.co 與 assets.mixkit.co。範本從 cdn.jsdelivr.net 載入固定版本的 GSAP。HyperFrames 由 npm 安裝，輸出時可能從 Google Fonts 下載中文字型。新增其他連線目標時，同步更新這一段。

## 寫程式時留意

Python 呼叫外部程式用參數陣列，不組 shell 字串。`build_mix.py` 會產生 `ffmpeg_mix.sh`，寫進去的檔名都要經過 `shlex.quote`，客戶檔名常有空格和中文。repo 裡不應出現任何金鑰，這套流程也用不到。

## 可以放心做的

在專案資料夾內建立、覆寫 `renders/`、`audio/` 的中間檔與混音輸出；執行 ffmpeg、ffprobe、`npx hyperframes`；下載使用者指定的 Mixkit 素材。這些不必逐一詢問。
