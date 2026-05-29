# gesture_pc_control

Webカメラ映像から手のジェスチャーを検出し、操作モードONのときだけPyAutoGUIでPC操作を行うローカルアプリです。

APIやクラウドサービスは使いません。`--no-control` を付けると、PC操作なしの検出表示だけで起動できます。

## 1. インストール

Windows PowerShellを開き、以下を実行します。

```powershell
cd C:\Users\Student\Desktop\gesture_pc_control
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

`py` が使えない場合は、Pythonをインストールしてから次を使います。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2. 起動方法

通常起動:

```powershell
python main.py
```

カメラ番号を変える:

```powershell
python main.py --camera 1
```

デバッグ表示つき:

```powershell
python main.py --debug
```

PC操作なしの検出モード:

```powershell
python main.py --no-control
```

終了はESCキーまたは `q` キーです。

## 3. config.yaml

設定は `config.yaml` で変更できます。

主な項目:

- `camera.index`: カメラ番号
- `camera.mirror`: 左右反転表示の有無
- `hands.cursor_hand`: カーソル移動に使う手
- `hands.action_hand`: クリックやキー操作に使う手
- `mode.on_gesture`: 操作モードONに使うジェスチャー
- `mode.off_gesture`: 操作モードOFFに使うジェスチャー
- `mode.on_hold_seconds`: ON判定に必要な保持秒数
- `mode.off_hold_seconds`: OFF判定に必要な保持秒数
- `actions`: 各ジェスチャーに対応する操作
- `safety.gesture_stable_frames`: 同じジェスチャーが何フレーム続いたら候補にするか
- `safety.gesture_hold_seconds`: ジェスチャー確定に必要な保持秒数
- `safety.pinch_min_hold_seconds`: pinchクリックに必要な保持秒数
- `safety.action_cooldown_seconds`: 通常操作のクールダウン秒数
- `mouse.sensitivity`: マウス感度
- `mouse.smoothing_alpha`: マウス移動のスムージング係数
- `mouse.screen_edge_margin_px`: 画面端マージン

操作指定の例:

```yaml
actions:
  pinch: mouse_left_click
  thumbs_up: key:enter
  peace: hotkey:alt+tab
```

## 4. 操作一覧

初期設定では以下です。操作モードONのときだけ実行されます。

| ジェスチャー | 操作 |
| --- | --- |
| 右手 `open_palm` 1.2秒保持 | 操作モードON |
| 右手 `fist` 0.7秒保持 | 操作モードOFF |
| 左手 `pointing` | 人差し指位置へマウス移動 |
| 右手 `pinch` | 左クリック |
| 右手 `peace` | Alt + Tab |
| 右手 `thumbs_up` | Enter |
| 右手 `swipe_right` | 右矢印キー |
| 右手 `swipe_left` | 左矢印キー |
| 右手 `open_palm` | Spaceキー |

操作モードON直後の `open_palm` はSpaceとして扱いません。一度別の形に変えてから再度 `open_palm` にしてください。

左手はカーソル移動専用、右手はクリックやキー操作専用です。スワイプ判定も右手だけを見るため、左手のマウス移動とは被りません。

## 5. ログ

操作イベントだけを `logs/gesture_log.csv` に保存します。

保存項目:

- `timestamp`
- `gesture`
- `action`
- `confidence_or_score`
- `control_mode`

毎フレームの検出結果は記録しないため、ログが急激に肥大化しにくい設計です。

## 6. 誤操作対策

- `--no-control` でまず検出だけ確認できます。
- 操作モードOFF中はPyAutoGUI操作を実行しません。
- 同じジェスチャーが複数フレーム、一定時間続いた場合だけ確定します。
- `pinch` は短すぎる場合クリックしません。
- 各操作にクールダウンがあります。
- マウスを画面左上に移動するとPyAutoGUIのFAILSAFEで安全停止します。
- ESCキーまたは `q` キーでも終了できます。

## 7. トラブルシューティング

### カメラが映らない

- Zoom、Teams、ブラウザなど、他のアプリがカメラを使っていないか確認してください。
- `python main.py --camera 1`、`--camera 2` のように番号を変えて試してください。
- Windowsの「設定 > プライバシーとセキュリティ > カメラ」でカメラ許可を確認してください。
- USBカメラの場合は抜き差ししてから再起動してください。

### MediaPipeのインストールで失敗する

- Python 3.10から3.12の利用を推奨します。
- `python -m pip install --upgrade pip` を実行してから再度 `pip install -r requirements.txt` を試してください。
- 会社や学校のネットワークではパッケージ取得がブロックされることがあります。
- うまくいかない場合は、エラーメッセージの最初と最後の20行を確認してください。

### PyAutoGUIが怖い、誤操作が心配

- 最初は必ず `python main.py --no-control --debug` でジェスチャー認識だけ確認してください。
- PC操作を試すときは、メモ帳など安全なアプリを前面にしてから始めてください。
- すぐ止めたい場合はマウスを画面左上へ移動してください。
- 感度が高すぎる場合は `config.yaml` の `mouse.sensitivity` を下げてください。
- 誤クリックがある場合は `safety.pinch_min_hold_seconds` や `safety.action_cooldown_seconds` を大きくしてください。

### 左右が逆に感じる

初期設定では鏡のように使えるよう `camera.mirror: true` です。反転したくない場合は `config.yaml` を変更するか、起動時に以下を使います。

```powershell
python main.py --no-mirror
```
