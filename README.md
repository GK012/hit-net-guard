# 哈工大（HIT）校园网开机自动联网 & 断网重连守护工具

> 专为 **哈尔滨工业大学（HIT）深澜校园网（`wp.hit.edu.cn` / `HIT-WLAN`）** 打造的纯本地 Windows 后台守护工具。  
> **电脑重启停在锁屏界面也能自动连 Wi-Fi 并完成认证，每 5 分钟静默巡检防掉线，零第三方依赖、无黑框弹窗、自动绕过系统代理。**

![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.8%2B%20(%E7%BA%AF%E6%A0%87%E5%87%86%E5%BA%93)-3776AB?style=flat-square)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20pip%20install-2EA44F?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)

---

## 为什么做这个工具？（适用场景）

在实验室或办公室放一台台式机、出门靠 **UU 远程 / ToDesk / 向日葵 / Windows 远程桌面** 连回去干活（跑仿真、写代码、传文件、挂实验）时，校园网常有两大痛点：

1. **校园网定时踢下线 / Wi-Fi 偶发断开**：人不在办公室，电脑断网后远程软件全部变灰失联；
2. **远程重启或 Windows 半夜更新重启**：重启后系统停留在 **Windows 锁屏密码界面**，没人点浏览器登录校园网，远程桌面彻底连不进去。

**`hit-net-guard`** 就是为了彻底解决这两个痛点而设计的。

---

## 核心特性

* **锁屏界面即可自动联网（SYSTEM 级开机自启）**：注册为 Windows `NT AUTHORITY\SYSTEM` 系统级计划任务，开机约 20 秒自动连接 `HIT-WLAN` 并完成深澜认证——**即使电脑重启后未输入锁屏密码进入桌面，也会先自动联网，远程桌面可直接连入**。
* **每 5 分钟后台静默巡检**：使用 `pythonw.exe` 静默运行，**绝不弹出黑框窗口**打扰画图、写论文或跑仿真；网络正常时不写冗余日志。
* **Wi-Fi 断线自动重连 + 深澜 Srun4K 原生协议**：检测到 Wi-Fi 断开时先自动调用 `netsh` 重连 `HIT-WLAN`，再完成 `get_challenge` → `xEncode` + 自定义 Base64 + `HMAC-MD5` + `SHA1` 校验 → `srun_portal` 认证全流程。
* **零第三方依赖**：100% Python 标准库实现，装好 Python 3 即可直接运行，**无需 `pip install` 任何包**。
* **自动绕过系统代理**：内置 `ProxyHandler({})`，即使电脑开启了各类代理软件，访问 `wp.hit.edu.cn` 也会强制直连校内网，避免认证请求被代理拦截。
* **纯本地隐私安全**：校园网学号与密码**仅保存在你本机的 `config.json` 中**（已被 `.gitignore` 忽略），不经过任何第三方服务器。

---

## 快速开始（3 步完成，约 1 分钟）

### 前置要求
* Windows 10 / 11
* 已安装 Python 3.8+（安装时勾选了 Add Python to PATH）
* 电脑曾连接过 `HIT-WLAN`（默认保存为系统 All User Wi-Fi 配置文件）

### 使用步骤

1. **下载本项目**
   ```bash
   git clone https://github.com/GK012/hit-net-guard.git
   ```
   或直接点击右上角 **`Code` → `Download ZIP`** 解压到任意固定目录（建议不要放在桌面或临时文件夹，安装定时任务后请勿随意移动目录）。

2. **配置校园网账号密码**
   * 双击运行 **`1_配置账号密码.bat`**，按提示输入你的校园网学号、密码和 Wi-Fi 名称（默认 `HIT-WLAN`），保存至本机 `config.json`。

3. **测试并安装开机自动守护**
   * 双击 **`2_查看状态与测试.bat`**，查看当前 Wi-Fi 及校园网在线状态（如果想实测重连，可在浏览器校园网页面手动点一次「注销」，再运行此脚本即可看到自动认证成功）。
   * 双击 **`3_安装后台定时守护.bat`**，在弹出的管理员权限窗口（UAC）中点击 **「是」**，看到绿色「安装成功」提示即可长期在后台运行。

---

## 文件说明

| 文件 | 说明 |
| :--- | :--- |
| `hit_net_guard.py` | 核心守护程序（Wi-Fi 检测重连 + 深澜 Srun4K 认证 + 日志轮转） |
| `config.example.json` | 配置文件模板（实际运行时自动读取/生成本地 `config.json`） |
| `1_配置账号密码.bat` | 交互式配置本机校园网账号密码（密码输入不可见） |
| `2_查看状态与测试.bat` | 一键查看校园网流量/余额/在线终端数，并执行一次巡检测试 |
| `3_安装后台定时守护.bat` | 一键提权安装 `SYSTEM` 级开机自动联网 + 每 5 分钟巡检任务 |
| `4_卸载后台定时守护.bat` | 一键彻底卸载后台定时任务 |
| `install_task.ps1` / `uninstall_task.ps1` | Windows 任务计划程序安装与卸载脚本 |

---

## 进阶用法与命令行参数

除了双击 `.bat`，也可以直接在终端调用：

```bash
python hit_net_guard.py --setup        # 交互式配置账号密码
python hit_net_guard.py --status       # 查看当前 Wi-Fi 与校园网状态（账号/IP/流量/余额/在线设备数）
python hit_net_guard.py --verbose      # 执行一次巡检并输出详细日志
python hit_net_guard.py --force-login  # 强制触发一次深澜认证登录
```

---

## 常见问题（FAQ）

<details>
<summary><b>1. 如何确认后台守护正在工作 / 查看历史掉线重连记录？</b></summary>

打开项目目录下的 `hit_net_guard.log` 即可查看（仅在检测到断网、触发重连或出现异常时写入，超过 512 KB 自动轮转，不会占满硬盘）。也可以打开 Windows「任务计划程序」，在任务列表中找到 `HIT_Net_Guard` 查看上次运行时间与状态。
</details>

<details>
<summary><b>2. 不同校区或有线网环境（<code>ac_id</code> 不同）能用吗？</b></summary>

可以。脚本默认 `ac_id` 为 `27`（适配 `https://wp.hit.edu.cn/srun_portal_pc?ac_id=27&theme=hit`），且运行时会自动尝试从认证页面提取实际 `ac_id` 与本机 IP。如果你是有线网或特定楼宇/校区：
* 可在 `config.json` 中手动修改 `ac_id`；
* 若使用有线网而非 Wi-Fi，可将 `wifi_ssid` 设为空字符串 `""`（脚本将跳过 Wi-Fi 切换逻辑，直接检测并认证校园网）。
</details>

<details>
<summary><b>3. 配合远程桌面使用时还有哪些推荐设置？</b></summary>

* Windows「设置 → 系统 → 电源」中将 **睡眠** 设为 **从不**（只关闭显示器即可）；
* 「设备管理器 → 网络适配器 → 无线网卡属性 → 电源管理」中取消勾选 **允许计算机关闭此设备以节约电源**；
* 建议主力远程软件（如 UU 远程）搭配一个备用远程软件，避免单点失联。
</details>

<details>
<summary><b>4. 如何彻底卸载？</b></summary>

双击运行 **`4_卸载后台定时守护.bat`**（点“是”确认管理员权限）即可删除后台任务，随后直接删除整个文件夹即可，无残留。
</details>

---

## 免责与安全声明

* 本工具仅用于**授权用户自动维护本人设备的正常校园网连接**，请遵守学校网络信息中心的相关使用规范。
* 所有配置与凭据均严格保留在用户本地 `config.json` 中，请勿将你本机的 `config.json` 上传至公开仓库或分享给他人。

如果这个小工具帮你在宿舍/图书馆顺畅连回了实验室台式机，欢迎点一个 **Star ⭐** 支持一下！
