export const metadata = { title: 'Projects', description: 'Manage projects' };
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (<html lang="en"><body>{children}</body></html>);
}
