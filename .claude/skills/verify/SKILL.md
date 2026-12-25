---
name: verify
description: 檢查 pixel-brand-video 的改動有沒有真的能用：實際跑混音、對拍、Logo 像素化與範本檢查，並設法弄壞它。改到 scripts/、build_mix.py、template 之後、交付或推送之前使用；只改文件時不需要。
user-invocable: true
---

在 repo 根目錄執行。

1. 跑全部檢查，並把畫面留下來：`python3 .claude/skills/verify/scripts/smoke.py --keep <暫存資料夾>`。只改到一部分時可以指定項目：`bpm logo cues mix template`。
2. 打開 `<暫存資料夾>/template/stills/` 的六張擷圖自己看：文字有沒有超出框、像素字型有沒有出來、Logo 有沒有變形。`hyperframes check` 抓不到「不好看」。
3. 針對這次的改動想辦法弄壞它。這個 repo 的錯多半不會報錯，只會默默少一段聲音或畫面，所以要量輸出，不能只看有沒有跑完。可以試：
   - 影片長度、FPS、比例和範本不同
   - 音效的 `pk`、`ss`、`d`、`st`、`rev` 兩兩組合，或放在開頭 0.5 秒內、片尾之後
   - 方形、直式、超大或超小的 Logo，沒有透明背景的 Logo
   - 檔名有空格或中文；檔案不存在
   - 不同版本的 FFmpeg（6 與 9 的選項不同）
4. 找到的問題修好後，把那個情況加進 `smoke.py`，並確認新檢查在修改前的程式上會失敗。
5. 回報跑了什麼、結果是什麼。沒跑成的項目貼出錯誤訊息，不要寫成通過。

測試素材都是程式合成的，不會連 Mixkit，所以 `fetch_mixkit.py` 不在檢查範圍內。改到它時，用 `music-list technology`、`sfx-list click` 和各下載一個檔案實測；連不到就照實說沒測。
