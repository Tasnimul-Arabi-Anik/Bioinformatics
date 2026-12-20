import "./globals.css";
import "./journey.css";
export const metadata = {
  title: "BioResearch · Research workspace",
  description: "Private bioinformatics projects, analyses and results",
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
