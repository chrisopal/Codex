# GLM-4 流式 API 对话系统

一个基于 GLM-4 模型的流式 API 调用系统，提供实时对话体验。支持流式和非流式两种输出模式。

## 功能特点

- ✨ **流式输出**: 实时显示 AI 响应，提供流畅的对话体验
- 🎨 **现代化 UI**: 精美的渐变设计和流畅的动画效果
- 💬 **对话历史**: 自动维护对话上下文
- 🔄 **双模式支持**: 可切换流式/非流式输出
- 📱 **响应式设计**: 完美适配移动端和桌面端
- ⚡ **快速响应**: 优化的前端渲染性能

## 技术栈

### 后端
- Node.js + Express
- OpenAI SDK (兼容 GLM API)
- Server-Sent Events (SSE) 用于流式传输

### 前端
- 原生 HTML/CSS/JavaScript
- 现代 CSS 渐变和动画
- EventSource API 处理 SSE

## 快速开始

### 1. 克隆项目

```bash
git clone <your-repo-url>
cd Codex
```

### 2. 安装依赖

```bash
npm install
```

### 3. 配置环境变量

复制 `.env.example` 并重命名为 `.env`：

```bash
cp .env.example .env
```

编辑 `.env` 文件，填入你的 GLM-4 API 密钥：

```env
GLM_API_KEY=your_api_key_here
GLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4/
GLM_MODEL=glm-4
PORT=3000
```

### 4. 启动服务器

开发模式（支持热重载）：
```bash
npm run dev
```

生产模式：
```bash
npm start
```

### 5. 访问应用

打开浏览器访问: `http://localhost:3000`

## API 文档

### 流式聊天接口

**POST** `/api/chat/stream`

请求体：
```json
{
  "message": "你好，请介绍一下自己",
  "history": [
    {"role": "user", "content": "上一条消息"},
    {"role": "assistant", "content": "上一条回复"}
  ]
}
```

响应：Server-Sent Events (SSE) 流

```
data: {"content":"你"}

data: {"content":"好"}

data: [DONE]
```

### 普通聊天接口

**POST** `/api/chat`

请求体：
```json
{
  "message": "你好",
  "history": []
}
```

响应：
```json
{
  "content": "你好！我是 GLM-4...",
  "usage": {
    "prompt_tokens": 10,
    "completion_tokens": 50,
    "total_tokens": 60
  }
}
```

### 健康检查

**GET** `/api/health`

响应：
```json
{
  "status": "ok",
  "timestamp": "2024-01-16T12:00:00.000Z"
}
```

## 项目结构

```
Codex/
├── server.js           # Express 服务器
├── package.json        # 项目依赖
├── .env               # 环境变量（需要创建）
├── .env.example       # 环境变量示例
├── public/            # 前端静态文件
│   ├── index.html    # 主页面
│   ├── style.css     # 样式文件
│   └── app.js        # 前端逻辑
└── README.md         # 项目文档
```

## 使用说明

### 前端界面

1. **发送消息**: 在输入框输入问题，点击发送按钮或按 Enter 键
2. **流式切换**: 使用右下角的开关切换流式/非流式输出模式
3. **清空对话**: 点击"清空对话"按钮重置会话
4. **状态指示**: 顶部显示当前连接状态

### 流式输出特点

- 实时显示 AI 生成的每个字符
- 提供更好的用户体验
- 适合长文本响应

### 非流式输出特点

- 等待完整响应后一次性显示
- 适合短文本或需要完整响应的场景

## 获取 GLM-4 API 密钥

1. 访问 [智谱 AI 开放平台](https://open.bigmodel.cn/)
2. 注册/登录账号
3. 在控制台创建 API 密钥
4. 将密钥配置到 `.env` 文件

## 常见问题

### Q: 无法连接到服务器？
A: 确保服务器已启动，检查端口是否被占用，查看控制台日志。

### Q: API 调用失败？
A: 检查 `.env` 文件中的 API 密钥是否正确，确认 GLM-4 API 服务状态。

### Q: 流式输出不工作？
A: 确保浏览器支持 EventSource API，检查网络连接是否稳定。

## 开发计划

- [ ] 添加用户认证
- [ ] 支持多会话管理
- [ ] 添加对话导出功能
- [ ] 支持图片上传
- [ ] 添加语音输入

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！
