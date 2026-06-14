## 1. 架构设计

```mermaid
flowchart TB
    subgraph Frontend["前端 Vue 3 + Vite"]
        A["波形编辑器<br/>wavesurfer.js"]
        B["剪辑操作层<br/>选区/复制/粘贴/移动"]
        C["音频处理面板<br/>降噪/EQ/压缩/LUFS"]
        D["多轨混音时间轴"]
        E["导出面板"]
        F["批量队列管理"]
    end

    subgraph Backend["后端 Python Flask"]
        G["文件上传 API"]
        H["剪辑操作 API<br/>pydub"]
        I["音频处理 API<br/>noisereduce / scipy"]
        J["混音 API<br/>pydub 混合"]
        K["导出转码 API<br/>ffmpeg-python"]
        L["批量任务队列<br/>异步执行"]
    end

    subgraph Storage["文件存储"]
        M["上传临时目录<br/>uploads/"]
        N["处理输出目录<br/>outputs/"]
    end

    A --> G
    B --> H
    C --> I
    D --> J
    E --> K
    F --> L
    G --> M
    H --> N
    I --> N
    J --> N
    K --> N
    L --> H
    L --> I
    L --> K
```

## 2. 技术说明
- 前端：Vue 3 + Vite + wavesurfer.js + Tailwind CSS + TypeScript
- 初始化工具：vite-init（vue-ts 模板）
- 后端：Python 3.10+ + Flask + pydub + noisereduce + ffmpeg-python + scipy
- 数据库：无（纯文件处理，无持久化存储）
- 端口：前后端端口均走环境变量（VITE_API_URL / FLASK_PORT）

## 3. 路由定义
| 路由 | 用途 |
|------|------|
| / | 编辑器主页（波形/剪辑/处理/混音/导出） |

> 单页应用，所有功能在一个页面内完成，通过面板切换和弹窗交互

## 4. API 定义

### 4.1 文件上传
```
POST /api/upload
Request: multipart/form-data, field: file (wav/mp3/m4a/flac)
Response: { id: string, filename: string, duration: number, channels: number, sample_rate: number, waveform: number[] }
```

### 4.2 获取波形数据
```
GET /api/waveform/:id
Response: { waveform: number[], duration: number, channels: number }
```

### 4.3 剪辑操作
```
POST /api/edit
Request: { file_id: string, operation: "delete_range"|"silence_range"|"delete_point"|"insert"|"copy"|"paste"|"move"|"fade_in"|"fade_out"|"volume", params: object }
Response: { file_id: string, duration: number, waveform: number[] }
```

### 4.4 音频处理
```
POST /api/process
Request: { file_id: string, operation: "denoise"|"silence_detect"|"eq"|"compress"|"lufs_normalize", params: object }
Response: { file_id: string, duration: number, waveform: number[] }

denoise params: { strength: number (0-1) }
silence_detect params: { threshold_db: number, min_duration_ms: number }
eq params: { low_gain: number, mid_gain: number, high_gain: number, low_freq: number, high_freq: number }
compress params: { threshold_db: number, ratio: number, attack_ms: number, release_ms: number }
lufs_normalize params: { target_lufs: number }
```

### 4.5 多轨混音
```
POST /api/mix
Request: { tracks: [{ file_id: string, start_ms: number, volume: number, muted: boolean }], output_format: string }
Response: { file_id: string, duration: number }
```

### 4.6 导出
```
POST /api/export
Request: { file_id: string, format: "mp3"|"wav"|"flac"|"m4a", bitrate: 128|192|320, sample_rate: 44100|48000, channels: 1|2 }
Response: 文件流下载
```

### 4.7 批量处理
```
POST /api/batch
Request: { tasks: [{ file_id: string, operations: [{ operation: string, params: object }] }] }
Response: { batch_id: string }

GET /api/batch/:id/status
Response: { status: "pending"|"processing"|"completed"|"failed", progress: number, results: [{ file_id: string, status: string }] }
```

### 4.8 撤销/重做
```
GET /api/history/:file_id
Response: { undo_stack: [{ operation: string, params: object }], redo_stack: [{ operation: string, params: object }] }

POST /api/undo/:file_id
Response: { file_id: string, duration: number, waveform: number[] }

POST /api/redo/:file_id
Response: { file_id: string, duration: number, waveform: number[] }
```

## 5. 服务端架构图

```mermaid
flowchart LR
    A["Flask Router<br/>路由层"] --> B["EditService<br/>剪辑服务"]
    A --> C["ProcessService<br/>处理服务"]
    A --> D["MixService<br/>混音服务"]
    A --> E["ExportService<br/>导出服务"]
    A --> F["BatchService<br/>批量服务"]
    B --> G["pydub<br/>音频操作"]
    C --> G
    C --> H["noisereduce<br/>降噪"]
    C --> I["scipy<br/>EQ/压缩"]
    D --> G
    E --> J["ffmpeg-python<br/>转码导出"]
    F --> B
    F --> C
    F --> E
```

## 6. 数据模型

### 6.1 内存数据模型（无数据库）
```mermaid
erDiagram
    AudioFile ||--o{ EditHistory : has
    AudioFile {
        string id PK
        string original_filename
        string filepath
        float duration
        int channels
        int sample_rate
        string format
        datetime created_at
    }
    EditHistory {
        string id PK
        string file_id FK
        string operation
        string params_json
        string result_filepath
        datetime created_at
    }
    BatchTask ||--|{ BatchItem : contains
    BatchTask {
        string id PK
        string status
        float progress
        datetime created_at
    }
    BatchItem {
        string id PK
        string batch_id FK
        string file_id FK
        string operations_json
        string status
        string result_filepath
    }
```

### 6.2 文件存储结构
```
uploads/
  {file_id}/
    original.ext        # 原始上传文件
    current.ext         # 当前编辑版本
    history/
      {history_id}.ext  # 历史版本（用于撤销）
outputs/
  {export_id}.ext       # 导出文件
```
