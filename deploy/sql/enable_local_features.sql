-- =============================================================================
-- enable_local_features.sql  (2026-09-09)
-- 四个功能本地化：启用智控台功能开关 + 知识库(RAG)接线到本地 local-rag-api
-- 数据库: xiaozhi_esp32_server  (127.0.0.1:3306  root/123456)
-- 幂等：可重复执行。
-- =============================================================================
USE `xiaozhi_esp32_server`;

-- 1) 启用四个功能开关：声纹识别 / 音色克隆 / 知识库 / MCP接入点
--    原值：voiceprintRecognition / voiceClone / knowledgeBase / mcpAccessPoint 的 enabled 均为 false
--    （vad / asr 保持 true；addressBook 不在本次范围，保持 false）
UPDATE `sys_params`
SET `param_value` = '{"groups":{"voiceManagement":["vad","asr"],"featureManagement":["voiceprintRecognition","voiceClone","knowledgeBase","mcpAccessPoint"]},"features":{"asr":{"name":"feature.asr.name","enabled":true,"description":"feature.asr.description"},"vad":{"name":"feature.vad.name","enabled":true,"description":"feature.vad.description"},"voiceClone":{"name":"feature.voiceClone.name","enabled":true,"description":"feature.voiceClone.description"},"knowledgeBase":{"name":"feature.knowledgeBase.name","enabled":true,"description":"feature.knowledgeBase.description"},"mcpAccessPoint":{"name":"feature.mcpAccessPoint.name","enabled":true,"description":"feature.mcpAccessPoint.description"},"voiceprintRecognition":{"name":"feature.voiceprintRecognition.name","enabled":true,"description":"feature.voiceprintRecognition.description"},"addressBook":{"name":"feature.addressBook.name","enabled":false,"description":"feature.addressBook.description"}}}'
WHERE `param_code` = 'system-web.menu';

-- 2) 知识库(RAG)模型配置 → 指向本地 local-rag-api (端口 8030)
--    原值：base_url = http://localhost, api_key = 你的RAG密钥
--    说明：本地 local-rag-api 暴露 RAGFlow 兼容 /api/v1/* 接口，
--          base_url 填本机回环地址，api_key 与 local-rag-api/data/.local-rag.yaml 保持一致。
UPDATE `ai_model_config`
SET `config_json` = '{"type":"ragflow","base_url":"http://127.0.0.1:8030","api_key":"<YOUR_RAG_FLOW_API_KEY>"}'
WHERE `id` = 'RAG_RAGFlow';