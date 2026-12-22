import { marked } from 'marked'
import DOMPurify from 'dompurify'

// 把 markdown 转成 HTML，再用 DOMPurify 清理，防止 XSS
marked.setOptions({ breaks: true })

export const renderMarkdown = (text: string): string => {
  if (!text) return ''
  const rawHtml = marked.parse(text, { async: false })
  return DOMPurify.sanitize(rawHtml)
}
