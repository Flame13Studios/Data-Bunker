import os
import sqlite3
import time
from typing import List, Tuple, Dict, Any, Optional
from rich.console import Console
from rich.table import Table

class DataBunkerCache:
    """
    Manages the low-level SQLite database lifecycle for Data-Bunker.
    Handles schema initialization, conditional search filters, and reads.
    """
    def __init__(self, db_name: str = "data_bunker.db") -> None:
        self.db_name: str = db_name
        self._initialize_database()

    def _initialize_database(self) -> None:
        """Creates the relational storage schema if it does not already exist."""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS inventory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_name TEXT NOT NULL,
                    absolute_path TEXT UNIQUE NOT NULL,
                    file_extension TEXT NOT NULL,
                    file_size_mb REAL NOT NULL,
                    date_indexed TEXT NOT NULL
                )
            """)
            conn.commit()

    def cache_discovered_assets(self, assets: List[Tuple[str, str, str, float]]) -> int:
        """Inserts unique asset records into storage, skipping pre-existing paths."""
        inserted_records: int = 0
        current_timestamp: str = time.strftime("%Y-%m-%d %H:%M:%S")
        
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            for name, path, ext, size in assets:
                try:
                    cursor.execute("""
                        INSERT OR IGNORE INTO inventory 
                        (file_name, absolute_path, file_extension, file_size_mb, date_indexed)
                        VALUES (?, ?, ?, ?, ?)
                    """, (name, path, ext, size, current_timestamp))
                    if cursor.rowcount > 0:
                        inserted_records += 1
                except sqlite3.Error:
                    continue
            conn.commit()
        return inserted_records

    def fetch_filtered_records(self, extension_filter: Optional[List[str]] = None, keyword: Optional[str] = None) -> List[Dict[str, Any]]:
        """Queries database records dynamically using relational criteria parameters."""
        records: List[Dict[str, Any]] = []
        query: str = "SELECT id, file_name, absolute_path, file_extension, file_size_mb, date_indexed FROM inventory"
        params: List[Any] = []
        conditions: List[str] = []

        if extension_filter:
            placeholders = ",".join(["?"] * len(extension_filter))
            conditions.append(f"file_extension IN ({placeholders})")
            params.extend(extension_filter)

        if keyword:
            conditions.append("file_name LIKE ?")
            params.append(f"%{keyword}%")

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        with sqlite3.connect(self.db_name) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, params)
            for row in cursor.fetchall():
                records.append(dict(row))
        return records

    def fetch_bunker_metrics(self) -> Dict[str, Any]:
        """Calculates storage footprint aggregate metrics using relational math models."""
        metrics = {"total_count": 0, "total_size_gb": 0.0, "videos": 0, "documents": 0}
        
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            
            # 1. Total summary stats
            cursor.execute("SELECT COUNT(*), SUM(file_size_mb) FROM inventory")
            count, total_mb = cursor.fetchone()
            metrics["total_count"] = count or 0
            metrics["total_size_gb"] = round((total_mb or 0.0) / 1024, 3)
            
            # 2. Extract specific segment volumes
            cursor.execute("SELECT COUNT(*) FROM inventory WHERE file_extension IN ('.MP4', '.MKV')")
            metrics["videos"] = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM inventory WHERE file_extension IN ('.PDF', '.EPUB')")
            metrics["documents"] = cursor.fetchone()[0] or 0
            
        return metrics

class MediaScanner:
    """Crawls a local folder path to flag matching media file configurations."""
    def __init__(self, target_directory: str) -> None:
        self.target_directory: str = target_directory
        self.valid_extensions: Tuple[str, ...] = (".mp4", ".mkv", ".pdf", ".epub")

    def run_directory_walk(self) -> List[Tuple[str, str, str, float]]:
        """Recursively parses targeted directories to collect valid media targets."""
        discovered_payload: List[Tuple[str, str, str, float]] = []
        if not os.path.exists(self.target_directory):
            return discovered_payload

        for root, _, files in os.walk(self.target_directory):
            for file in files:
                file_ext: str = os.path.splitext(file)[1].lower()
                if file_ext in self.valid_extensions:
                    full_path: str = os.path.abspath(os.path.join(root, file))
                    try:
                        bytes_size: int = os.path.getsize(full_path)
                        mb_size: float = round(bytes_size / (1024 * 1024), 2)
                    except OSError:
                        mb_size = 0.0
                    discovered_payload.append((file, full_path, file_ext.upper(), mb_size))
        return discovered_payload

def render_dashboard(records: List[Dict[str, Any]], metrics: Dict[str, Any], context_title: str = "ALL ASSETS") -> None:
    """Draws an updated terminal dashboard complete with live system metrics telemetry."""
    console: Console = Console()
    
    # Render telemetry panel information first
    console.print("\n[bold magenta]📊 DATA-BUNKER SECURE METRICS TELEMETRY[/bold magenta]")
    console.print(
        f" [dim]Vault Footprint:[/dim] [green]{metrics['total_size_gb']:.3f} GB[/green] | "
        f"[dim]Total Inventory Count:[/dim] [cyan]{metrics['total_count']}[/cyan] items\n"
        f" [dim]Video Streams Archiving:[/dim] [deep_sky_blue1]🎬 {metrics['videos']}[/deep_sky_blue1] | "
        f"[dim]Library Volumes Archiving:[/dim] [spring_green3]📚 {metrics['documents']}[/spring_green3]"
    )
    
    table: Table = Table(
        title=f"🔒 DATA-BUNKER LOG: {context_title.upper()}",
        header_style="bold magenta",
        box=None
    )
    
    table.add_column("Index ID", justify="center", style="dim")
    table.add_column("Asset Name", justify="left", style="cyan")
    table.add_column("Format", justify="center")
    table.add_column("Storage Footprint", justify="right", style="green")
    table.add_column("Absolute Storage Path Location", justify="left", style="yellow")
    
    for row in records:
        ext: str = row["file_extension"]
        if ext in [".MP4", ".MKV"]:
            format_display: str = f"[bold deep_sky_blue1]🎬 {ext}[/bold deep_sky_blue1]"
        else:
            format_display = f"[bold spring_green3]📚 {ext}[/bold spring_green3]"

        table.add_row(
            str(row["id"]),
            row["file_name"],
            format_display,
            f"{row['file_size_mb']:.2f} MB",
            row["absolute_path"]
        )

    console.print(table)
    console.print(f"\n ── [QUERY COMPLETE]: Filtered View Returned {len(records)} Records. ──\n")

def main() -> None:
    console: Console = Console()
    console.print("[bold magenta]── WELCOME TO THE DATA-BUNKER SYSTEM ──[/bold magenta]\n")
    
    TARGET_TEST_FOLDER: str = os.getcwd()

    scanner: MediaScanner = MediaScanner(target_directory=TARGET_TEST_FOLDER)
    cache: DataBunkerCache = DataBunkerCache(db_name="data_bunker.db")

    print(f"[BUNKER SCAN]: Re-indexing changes inside: {TARGET_TEST_FOLDER}...")
    found_assets = scanner.run_directory_walk()
    new_writes = cache.cache_discovered_assets(found_assets)
    if new_writes > 0:
        print(f"[DATABASE]: Vault updated. Logged {new_writes} new assets.")

    while True:
        # Pull latest metric parameters on every loop run
        current_metrics = cache.fetch_bunker_metrics()
        
        print("\nBunker Command System Menu:")
        print(" [1] View All Inventory Records")
        print(" [2] Isolate Video Vault Only (.MP4, .MKV)")
        print(" [3] Isolate Document Vault Only (.PDF, .EPUB)")
        print(" [4] Execute Target Keyword Text Search")
        print(" [5] Secure Bunker & Exit System")
        
        choice: str = input("\nEnter system command option (1-5): ").strip()
        
        if choice == "1":
            results = cache.fetch_filtered_records()
            render_dashboard(results, current_metrics, "Complete Archive Inventory")
        elif choice == "2":
            results = cache.fetch_filtered_records(extension_filter=[".MP4", ".MKV"])
            render_dashboard(results, current_metrics, "Video Streams Module")
        elif choice == "3":
            results = cache.fetch_filtered_records(extension_filter=[".PDF", ".EPUB"])
            render_dashboard(results, current_metrics, "Document Vault Module")
        elif choice == "4":
            search_term: str = input("Enter asset keyword search phrase: ").strip()
            results = cache.fetch_filtered_records(keyword=search_term)
            render_dashboard(results, current_metrics, f"Search Results for '{search_term}'")
        elif choice == "5":
            console.print("\n[bold red]── [SHUTDOWN]: Clearing memory matrices. Data-Bunker Sealed. ──[/bold red]\n")
            break
        else:
            print("\n⚠️ Invalid command code. Enter a value from 1 to 5.")

if __name__ == "__main__":
    main()