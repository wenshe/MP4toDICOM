# ⚠️ 生成聲明
本專案之程式碼主要由 OpenAI Codex 生成，內容僅供參考與開發輔助使用。
使用前請自行審查、測試與驗證，並自行承擔導入與執行風險。

# MP4ToImages

將 MP4 檔案的每一個 frame 轉成 PNG 圖片。

## 環境需求

- Python 3.9+
- `opencv-python`
- `pydicom`

## 安裝

```bash
pip install -r requirements.txt
```

## MP4 轉 PNG

```bash
python mp4toimages.py input.mp4 output_images
```

預設輸出檔名格式為 8 位數補零，例如：`00000000.png`、`00000001.png`。

若要從 `12345678.png` 開始編號：

```bash
python mp4toimages.py input.mp4 output_images --start-index 12345678
```

可自訂位數（預設 8）：

```bash
python mp4toimages.py input.mp4 output_images --digits 8
```

## MP4 轉 Multi-frame DICOM

可將 MP4 轉成 Multi-frame True Color Secondary Capture Image（DICOM）。

`mp4todicom.py` 目前使用 **JPEG lossy transfer syntax**：`1.2.840.10008.1.2.4.50`。

```bash
python mp4todicom.py input.mp4 output.dcm --patient-id MRN123456
```

可選參數：

```bash
python mp4todicom.py input.mp4 output.dcm --patient-id MRN123456 --patient-name "DOE^JOHN" --study-description "Video Conversion" --series-description "SC Multi-frame" --jpeg-quality 90
```

