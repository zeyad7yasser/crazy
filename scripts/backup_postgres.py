import datetime
import subprocess


if __name__ == "__main__":
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    output = f"gamezone-{timestamp}.dump"
    subprocess.run([
        "docker", "compose", "exec", "-T", "postgres",
        "pg_dump", "-U", "gamezone", "-d", "gamezone", "-Fc",
    ], stdout=open(output, "wb"), check=True)
    print(output)
