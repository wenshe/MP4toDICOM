# ⚠️ 生成聲明
本專案之程式碼主要由 OpenAI Codex 生成，內容僅供參考與開發輔助使用。
使用前請自行審查、測試與驗證，並自行承擔導入與執行風險。

# MP4toDICOM

此專案提供兩個 Python CLI 工具：

- `mp4toimages.py`：將 MP4 每一個 frame 匯出為 PNG 檔
- `mp4todicom.py`：將 MP4 轉成 Multi-frame True Color Secondary Capture DICOM

## 環境需求

- Python 3.9+
- `opencv-python`
- `pydicom`

## 安裝

```bash
pip install -r requirements.txt
```

## 功能 1：MP4 轉 PNG 序列

### 指令

```bash
python mp4toimages.py <input.mp4> <output_dir> [--start-index N] [--digits D]
```

### 參數

- `<input.mp4>`：輸入 MP4 路徑
- `<output_dir>`：輸出資料夾（不存在會自動建立）
- `--start-index`：輸出檔名起始編號，預設 `0`
- `--digits`：檔名補零位數，預設 `8`

### 範例

```bash
python mp4toimages.py input.mp4 output_images
python mp4toimages.py input.mp4 output_images --start-index 12345678 --digits 8
```

輸出檔名格式範例：`00000000.png`、`00000001.png`。

## 功能 2：MP4 轉 Multi-frame DICOM

### 指令

```bash
python mp4todicom.py <input.mp4> <output.dcm> --patient-id <MRN> [--patient-name NAME] [--study-description TEXT] [--series-description TEXT] [--jpeg-quality Q]
```

### 必填參數

- `<input.mp4>`：輸入 MP4 路徑
- `<output.dcm>`：輸出 DICOM 路徑
- `--patient-id`：病歷號（DICOM `(0010,0020)`）

### 可選參數（預設值）

- `--patient-name`：`ANONYMOUS`
- `--study-description`：`MP4 to DICOM`
- `--series-description`：`Multi-frame True Color SC`
- `--jpeg-quality`：`90`（範圍 `1-100`）

### 範例

```bash
python mp4todicom.py input.mp4 output.dcm --patient-id MRN123456
python mp4todicom.py input.mp4 output.dcm --patient-id MRN123456 --patient-name "DOE^JOHN" --study-description "Video Conversion" --series-description "SC Multi-frame" --jpeg-quality 90
```

## DICOM 產出重點

- SOP Class UID：`1.2.840.10008.5.1.4.1.1.7.4`（Multi-frame True Color Secondary Capture Image）
- Transfer Syntax UID：`1.2.840.10008.1.2.4.50`（JPEG Baseline, lossy）
- `PhotometricInterpretation`：`YBR_FULL_422`
- `NumberOfFrames`：依 MP4 frame 數自動填入
- `FrameTime`：優先由 MP4 FPS 換算；若無法取得 FPS，預設約 `33 ms`

## 目前限制

- 輸入影片需可由 OpenCV 正常讀取
- 影片所有 frame 需為一致解析度
- 目前預期 3-channel 彩色 frame

## 專案檔案

- `mp4toimages.py`：MP4 -> PNG
- `mp4todicom.py`：MP4 -> Multi-frame DICOM
- `requirements.txt`：相依套件
