export function PrivacyNotice() {
  return (
    <details className="mx-auto mt-2 max-w-3xl text-xs leading-6 text-[var(--ink-soft)]">
      <summary>提问与图片的数据去向</summary>
      <div className="mt-2 rounded-lg border border-[var(--line)] bg-[var(--surface)] p-3">
        <p>
          发送问题后，文字和最近最多 6
          轮已完成对话会传到问答后端。生成服务会接收问题、筛选后的对话背景和检索资料；可选机器核验开启时，还会发送候选结论与关联片段。
        </p>
        <p className="mt-2">
          主动使用“核实健康说法”时，确认的说法和匹配专题原文会交给模型比较，不发送聊天历史。普通问答的核验开关不因此改变。
        </p>
        <p className="mt-2">
          本地识图在浏览器内处理图片；云端识图会上传图片并转交配置的模型服务。识别文字先供你校对，放入输入框后仍需点击发送。点击已收录名称会直接发送该名称的知识问题。
        </p>
        <p className="mt-2">
          当前页面不持久保存聊天记录，刷新或新建会话会清空页面内容。后端运行日志记录问题摘要与处理指标；生成组件可能写入缓存。新建会话不会删除服务端记录，模型服务的数据保留按服务方配置处理。请先移除姓名、证件号等无关信息。
        </p>
        <p className="mt-2">
          语音输入与在线朗读可能使用浏览器提供的联网服务，数据去向取决于浏览器及所选声音。
        </p>
      </div>
    </details>
  );
}
