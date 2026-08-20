# Doubao Link Resolver API

独立的豆包公开分享链接解析服务，专门返回可下载、可预览的原始图片或视频。它不承担图片/视频去水印，不依赖 GPT Site，也不保存用户素材。

## Render

仓库已经包含 `render.yaml`，创建 Render Web Service 时选择这个仓库即可：

- Service name: `doubao-link-resolver-api`
- Runtime: Docker
- Health check: `/healthz`
- Expected URL: `https://doubao-link-resolver-api.onrender.com`

Render Free 实例休眠后第一次请求会有冷启动延迟。服务只在请求期间把远程媒体读入内存，响应结束后不保存素材。

## API

### Binary output

```bash
curl -L -X POST "https://doubao-link-resolver-api.onrender.com/api/v1/resolve" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://www.doubao.com/thread/your-thread-id"}' \
  -o doubao-original.mp4
```

### Base64 output

```bash
curl -X POST "https://doubao-link-resolver-api.onrender.com/api/v1/resolve?output=base64" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://www.doubao.com/thread/your-thread-id"}'
```

Base64 输出限制为 12 MiB；默认二进制输出限制为 300 MB。

Endpoints:

- `POST /api/resolve-link`: 页面使用的二进制解析接口
- `POST /api/v1/resolve`: 开发者和 Agent/工作流调用的稳定 API
- `GET /api/v1/health`: 健康检查
- `OPTIONS /api/*`: 跨域预检
