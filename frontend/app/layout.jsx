import './globals.css'
import Navbar from '@/components/Navbar'

export const metadata = {
  title: 'AI Document Services',
  description: 'Transform your document workflow with intelligent AI-powered tools',
}

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-gray-50 dark:bg-gray-900">
        <Navbar />
        {children}
      </body>
    </html>
  )
}

