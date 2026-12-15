//! Seat sqlcache: the state connection keeps at most 256 KiB of pages (`session::CACHE_SIZE_KIB`), and nothing it
//! answers changes. Each test runs the product's `connect` and, beside it, a connection opened the way v0.6.26's Python
//! does (SQLite's default cache), so a cap that is gone, or one that changed a row or an error, fails here.

use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;

use car_machine::json::Value;
use car_store::session::{BUSY_TIMEOUT, CACHE_SIZE_KIB, Links, connect};
use car_store::{Options, Store};
use rusqlite::{Connection, OpenFlags, ffi};

const NOW: f64 = 1_700_000_100.0;
/// SQLite's own default (`SQLITE_DEFAULT_CACHE_SIZE`), which Python's connection keeps.
const DEFAULT_CACHE_SIZE: i64 = -2000;

fn scratch(name: &str) -> PathBuf {
    static NEXT: AtomicUsize = AtomicUsize::new(0);
    let folder = std::env::temp_dir().join(format!(
        "car-sqlcache-test-{}-{}-{name}",
        std::process::id(),
        NEXT.fetch_add(1, Ordering::Relaxed)
    ));
    let _ = std::fs::remove_dir_all(&folder);
    std::fs::create_dir_all(&folder).unwrap();
    folder
}

/// A scratch folder, removed when dropped (after the connections declared below it).
struct Folder(PathBuf);

impl Folder {
    fn new(name: &str) -> Folder {
        Folder(scratch(name))
    }
    fn file(&self) -> PathBuf {
        self.0.join("state.sqlite")
    }
}

impl Drop for Folder {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

struct StdLinks;

impl Links for StdLinks {
    fn is_symlink(&self, path: &Path) -> bool {
        std::fs::symlink_metadata(path).is_ok_and(|found| found.file_type().is_symlink())
    }
}

/// What `sqlite3.connect(path, timeout=10, isolation_level=None)` gives: SQLite's default cache.
fn python_way(path: &Path) -> Connection {
    let flags = OpenFlags::SQLITE_OPEN_READ_WRITE
        | OpenFlags::SQLITE_OPEN_CREATE
        | OpenFlags::SQLITE_OPEN_NO_MUTEX;
    let connection = Connection::open_with_flags(path, flags).unwrap();
    connection.busy_timeout(BUSY_TIMEOUT).unwrap();
    connection
}

fn cache_size(connection: &Connection) -> i64 {
    connection
        .query_row("PRAGMA cache_size", [], |row| row.get(0))
        .unwrap()
}

/// The bytes of pages this connection holds now (`SQLITE_DBSTATUS_CACHE_USED`).
fn cache_used(connection: &Connection) -> i64 {
    let (mut now, mut high) = (0, 0);
    // SAFETY: the handle of a connection open in this test; the two integers are ours.
    let asked = unsafe {
        ffi::sqlite3_db_status(
            connection.handle(),
            ffi::SQLITE_DBSTATUS_CACHE_USED,
            &mut now,
            &mut high,
            0,
        )
    };
    assert_eq!(asked, ffi::SQLITE_OK);
    i64::from(now)
}

/// About `megabytes` MB in a table of 3,000-byte rows (one page each), written in one transaction on `connection`.
fn fill(connection: &Connection, megabytes: usize) {
    connection
        .execute_batch(
            "CREATE TABLE IF NOT EXISTS big (id INTEGER PRIMARY KEY, body BLOB NOT NULL)",
        )
        .unwrap();
    connection.execute_batch("BEGIN IMMEDIATE").unwrap();
    let mut insert = connection
        .prepare("INSERT INTO big (body) VALUES (?1)")
        .unwrap();
    for index in 0..megabytes * 350 {
        insert.execute([vec![(index % 251) as u8; 3000]]).unwrap();
    }
    drop(insert);
    connection.execute_batch("COMMIT").unwrap();
}

/// A whole-table read: (rows, bytes of body).
fn read_whole(connection: &Connection) -> (i64, i64) {
    connection
        .query_row("SELECT COUNT(*), SUM(LENGTH(body)) FROM big", [], |row| {
            Ok((row.get(0)?, row.get(1)?))
        })
        .unwrap()
}

#[test]
fn a_store_opened_the_products_way_reports_the_capped_cache() {
    let folder = Folder::new("pragma");
    let store = Store::open_with(
        &folder.0,
        Options {
            migrate: false,
            check: true,
            clock: Box::new(|| NOW),
            links: Arc::new(StdLinks),
        },
    )
    .expect("opens");
    assert_eq!(CACHE_SIZE_KIB, 256);
    assert_eq!(
        store.pragma("cache_size").unwrap(),
        Value::from(-256i64),
        "the state connection's cache_size"
    );
    // The rest of the open is as it was: only the cache differs from Python's connection.
    assert_eq!(
        store.pragma("busy_timeout").unwrap(),
        Value::from(10_000i64)
    );
    assert_eq!(store.pragma("foreign_keys").unwrap(), Value::from(1i64));
    assert_eq!(store.pragma("synchronous").unwrap(), Value::from(2i64));
    assert_eq!(store.pragma("journal_mode").unwrap(), Value::from("delete"));
    drop(store);
    // `connect` itself (the downgrade, the legacy import and the harness's reads open through it) and Python's way.
    let mine = connect(&folder.file()).unwrap();
    assert_eq!(cache_size(&mine), -256);
    assert_eq!(cache_size(&python_way(&folder.file())), DEFAULT_CACHE_SIZE);
    // A setting of the connection: the file does not carry it to the next one, and holds nothing of it.
    drop(mine);
    assert_eq!(cache_size(&python_way(&folder.file())), DEFAULT_CACHE_SIZE);
}

#[test]
fn a_state_well_past_a_megabyte_read_whole_holds_a_small_multiple_of_the_cap() {
    let folder = Folder::new("held");
    let capped = connect(&folder.file()).unwrap();
    fill(&capped, 3);
    let size = std::fs::metadata(folder.file()).unwrap().len();
    assert!(size > 2_000_000, "the state is {size} bytes");
    let cap = CACHE_SIZE_KIB * 1024;

    let rows = read_whole(&capped);
    let held = cache_used(&capped);
    assert!(
        held <= 2 * cap,
        "a cache of {held} bytes holds more than twice its {cap}-byte cap after a whole-table read"
    );

    // The same read on a connection of Python's kind holds most of the file: this is what the cap is for.
    let default = python_way(&folder.file());
    assert_eq!(read_whole(&default), rows, "the same rows");
    let default_held = cache_used(&default);
    assert!(
        default_held > 4 * held && default_held > 4 * cap,
        "the default cache holds {default_held} bytes against the capped {held}"
    );
}

/// What a reader saw while a writer held a transaction open: the count at each look, or the error's text.
type Looks = Vec<Result<i64, String>>;

fn count(connection: &Connection) -> Result<i64, String> {
    connection
        .query_row("SELECT COUNT(*) FROM big", [], |row| row.get(0))
        .map_err(|error| error.to_string())
}

/// A writer holds one transaction that adds `rows` rows (a page each), 10 rows after another; a reader on a second
/// connection (no wait on a lock) counts after every 10 and after the commit. Returns (the looks while the
/// transaction was open, the look after the commit, the writer's own count).
fn one_transaction(
    open: &dyn Fn(&Path) -> Connection,
    rows: usize,
) -> (Looks, Result<i64, String>, i64) {
    let folder = Folder::new("two");
    let writer = open(&folder.file());
    writer
        .execute_batch("CREATE TABLE big (id INTEGER PRIMARY KEY, body BLOB NOT NULL)")
        .unwrap();
    {
        let mut insert = writer
            .prepare("INSERT INTO big (body) VALUES (?1)")
            .unwrap();
        for _ in 0..10 {
            insert.execute([vec![1u8; 3000]]).unwrap();
        }
    }
    let reader = open(&folder.file());
    reader.busy_timeout(Duration::from_millis(0)).unwrap();
    let mut looks = vec![count(&reader)];
    writer.execute_batch("BEGIN IMMEDIATE").unwrap();
    let mut insert = writer
        .prepare("INSERT INTO big (body) VALUES (?1)")
        .unwrap();
    for done in 0..rows {
        insert.execute([vec![2u8; 3000]]).unwrap();
        if done % 10 == 9 {
            looks.push(count(&reader));
        }
    }
    drop(insert);
    writer.execute_batch("COMMIT").unwrap();
    (looks, count(&reader), count(&writer).unwrap())
}

#[test]
fn a_transaction_inside_the_cache_gives_the_other_connection_what_it_gave_before() {
    // 30 pages of rows and a few more for the tree: well inside 64 pages.
    let capped = one_transaction(&|path| connect(path).unwrap(), 30);
    let python = one_transaction(&python_way, 30);
    assert_eq!(
        capped, python,
        "the reader's looks, the commit and the count"
    );
    assert_eq!(capped.0, vec![Ok(10); 4], "the old rows until the commit");
    assert_eq!(capped.1, Ok(40));
    assert_eq!(capped.2, 40);
}

#[test]
fn a_transaction_past_the_cache_commits_the_same_rows_and_a_reader_is_never_given_a_wrong_one() {
    let capped = one_transaction(&|path| connect(path).unwrap(), 400);
    let python = one_transaction(&python_way, 400);
    // The writer's rows and the committed state are the same, and a read is the old rows or a refusal, never a half.
    assert_eq!((&capped.1, capped.2), (&python.1, python.2));
    assert_eq!((&capped.1, capped.2), (&Ok(410), 410));
    assert_eq!(
        python.0,
        vec![Ok(10); 41],
        "a default cache never writes before the commit"
    );
    for look in &capped.0 {
        assert!(
            matches!(look, Ok(10)) || look == &Err("database is locked".to_string()),
            "a look at {look:?}"
        );
    }
    // The one difference, held so it is known: once the transaction has more dirty pages than the cache, SQLite writes
    // them out and takes its exclusive lock early, and a reader is refused until the commit (the product's reader
    // waits its busy timeout, ten seconds, instead of failing at once).
    assert_eq!(capped.0[..3], [Ok(10), Ok(10), Ok(10)], "inside the cache");
    assert!(
        capped.0[10..].iter().all(|look| look.is_err()),
        "after the cache is spent: {:?}",
        capped.0
    );
}

#[test]
fn a_reader_that_waits_out_a_large_transaction_reads_its_committed_rows() {
    let folder = Folder::new("wait");
    let writer = connect(&folder.file()).unwrap();
    fill(&writer, 1);
    let rows = read_whole(&writer).0;
    let reader = connect(&folder.file()).unwrap();
    assert_eq!(count(&reader), Ok(rows));
    writer.execute_batch("BEGIN IMMEDIATE").unwrap();
    {
        let mut insert = writer
            .prepare("INSERT INTO big (body) VALUES (?1)")
            .unwrap();
        for _ in 0..400 {
            insert.execute([vec![9u8; 3000]]).unwrap();
        }
    }
    let begun = std::time::Instant::now();
    let reading = std::thread::spawn(move || (count(&reader), begun.elapsed()));
    std::thread::sleep(Duration::from_millis(300));
    writer.execute_batch("COMMIT").unwrap();
    let (answer, waited) = reading.join().unwrap();
    assert_eq!(
        answer,
        Ok(rows + 400),
        "no error, and the rows of the commit"
    );
    assert!(
        waited >= Duration::from_millis(250),
        "it waited for the commit: {waited:?}"
    );
}
