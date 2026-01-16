// DOM 元素
const chatMessages = document.getElementById('chatMessages');
const userInput = document.getElementById('userInput');
const sendBtn = document.getElementById('sendBtn');
const clearBtn = document.getElementById('clearBtn');
const streamToggle = document.getElementById('streamToggle');
const statusText = document.getElementById('statusText');
const statusIndicator = document.getElementById('statusIndicator');

// 聊天历史
let chatHistory = [];
let isStreaming = false;

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    checkServerStatus();
    setupEventListeners();
});

// 设置事件监听器
function setupEventListeners() {
    sendBtn.addEventListener('click', handleSend);
    clearBtn.addEventListener('click', handleClear);

    userInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    });

    // 自动调整输入框高度
    userInput.addEventListener('input', () => {
        userInput.style.height = 'auto';
        userInput.style.height = userInput.scrollHeight + 'px';
    });
}

// 检查服务器状态
async function checkServerStatus() {
    try {
        const response = await fetch('/api/health');
        const data = await response.json();
        if (data.status === 'ok') {
            updateStatus('准备就绪', 'success');
        }
    } catch (error) {
        updateStatus('服务器连接失败', 'error');
        console.error('服务器状态检查失败:', error);
    }
}

// 更新状态
function updateStatus(text, type = 'success') {
    statusText.textContent = text;
    statusIndicator.style.background = type === 'success' ? '#4ade80' : '#ef4444';
}

// 处理发送消息
async function handleSend() {
    const message = userInput.value.trim();

    if (!message || isStreaming) {
        return;
    }

    // 清空输入框
    userInput.value = '';
    userInput.style.height = 'auto';

    // 添加用户消息
    addMessage(message, 'user');

    // 添加历史记录
    chatHistory.push({ role: 'user', content: message });

    // 根据是否启用流式选择不同的发送方式
    if (streamToggle.checked) {
        await sendStreamMessage(message);
    } else {
        await sendNormalMessage(message);
    }
}

// 发送流式消息
async function sendStreamMessage(message) {
    isStreaming = true;
    sendBtn.disabled = true;
    updateStatus('生成中...', 'processing');

    // 移除欢迎消息
    removeWelcomeMessage();

    // 创建助手消息容器
    const messageDiv = createMessageElement('', 'assistant');
    const contentDiv = messageDiv.querySelector('.message-content');

    // 添加打字指示器
    contentDiv.innerHTML = '<div class="typing-indicator"><span></span><span></span><span></span></div>';

    try {
        const response = await fetch('/api/chat/stream', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                message,
                history: chatHistory.slice(0, -1), // 不包含当前消息
            }),
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullContent = '';
        let firstChunk = true;

        while (true) {
            const { done, value } = await reader.read();

            if (done) {
                break;
            }

            const chunk = decoder.decode(value);
            const lines = chunk.split('\n');

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const data = line.slice(6);

                    if (data === '[DONE]') {
                        break;
                    }

                    try {
                        const parsed = JSON.parse(data);

                        if (parsed.error) {
                            throw new Error(parsed.error);
                        }

                        if (parsed.content) {
                            // 第一次接收到内容时移除打字指示器
                            if (firstChunk) {
                                contentDiv.innerHTML = '';
                                firstChunk = false;
                            }

                            fullContent += parsed.content;
                            contentDiv.textContent = fullContent;

                            // 自动滚动到底部
                            scrollToBottom();
                        }
                    } catch (e) {
                        // 忽略 JSON 解析错误
                    }
                }
            }
        }

        // 添加到历史记录
        if (fullContent) {
            chatHistory.push({ role: 'assistant', content: fullContent });
        }

        updateStatus('准备就绪', 'success');

    } catch (error) {
        console.error('流式消息错误:', error);
        contentDiv.innerHTML = `<span class="error-message">错误: ${error.message}</span>`;
        updateStatus('发生错误', 'error');
    } finally {
        isStreaming = false;
        sendBtn.disabled = false;
    }
}

// 发送普通消息
async function sendNormalMessage(message) {
    isStreaming = true;
    sendBtn.disabled = true;
    updateStatus('生成中...', 'processing');

    // 移除欢迎消息
    removeWelcomeMessage();

    // 创建助手消息容器并添加打字指示器
    const messageDiv = createMessageElement('', 'assistant');
    const contentDiv = messageDiv.querySelector('.message-content');
    contentDiv.innerHTML = '<div class="typing-indicator"><span></span><span></span><span></span></div>';

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                message,
                history: chatHistory.slice(0, -1),
            }),
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const data = await response.json();

        if (data.error) {
            throw new Error(data.error);
        }

        // 显示完整响应
        contentDiv.textContent = data.content;

        // 添加到历史记录
        chatHistory.push({ role: 'assistant', content: data.content });

        updateStatus('准备就绪', 'success');
        scrollToBottom();

    } catch (error) {
        console.error('消息发送错误:', error);
        contentDiv.innerHTML = `<span class="error-message">错误: ${error.message}</span>`;
        updateStatus('发生错误', 'error');
    } finally {
        isStreaming = false;
        sendBtn.disabled = false;
    }
}

// 添加消息到聊天界面
function addMessage(content, role) {
    removeWelcomeMessage();
    createMessageElement(content, role);
    scrollToBottom();
}

// 创建消息元素
function createMessageElement(content, role) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.textContent = role === 'user' ? '👤' : '🤖';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.textContent = content;

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(contentDiv);

    chatMessages.appendChild(messageDiv);

    return messageDiv;
}

// 移除欢迎消息
function removeWelcomeMessage() {
    const welcomeMsg = chatMessages.querySelector('.welcome-message');
    if (welcomeMsg) {
        welcomeMsg.remove();
    }
}

// 清空对话
function handleClear() {
    if (confirm('确定要清空所有对话吗？')) {
        chatMessages.innerHTML = `
            <div class="welcome-message">
                <h2>欢迎使用 GLM-4 对话系统</h2>
                <p>这是一个基于 GLM-4 模型的流式对话界面，支持实时响应。</p>
                <p>请在下方输入您的问题开始对话...</p>
            </div>
        `;
        chatHistory = [];
        updateStatus('准备就绪', 'success');
    }
}

// 滚动到底部
function scrollToBottom() {
    chatMessages.scrollTop = chatMessages.scrollHeight;
}
