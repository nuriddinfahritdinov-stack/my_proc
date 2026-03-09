import docker
import time
from datetime import datetime, timedelta
import random

class DockerManager:
    def __init__(self):
        try:
            self.client = docker.from_env()
        except Exception as e:
            print(f"Error connecting to Docker daemon: {e}")
            raise

    def _get_free_port(self):
        # Simplistic port picker for demo purposes. 
        # In production, use a more robust port management system.
        return random.randint(20000, 30000)

    def start_session(self, user_id, db_type='postgres'):
        """
        Starts a temporary container for the user.
        """
        port = self._get_free_port()
        container_name = f"user_{user_id}_{db_type}_{int(time.time())}"
        
        image = "postgres:alpine" if db_type == 'postgres' else "mongo:latest"
        environment = {}
        
        if db_type == 'postgres':
            environment = {"POSTGRES_PASSWORD": "password"}
            internal_port = 5432
        else:
            internal_port = 27017

        try:
            container = self.client.containers.run(
                image,
                name=container_name,
                detach=True,
                ports={f'{internal_port}/tcp': port},
                environment=environment,
                labels={"managed_by": "db_learning_platform", "user_id": str(user_id)},
                auto_remove=True # Automatically remove when stopped
            )
            return {
                "container_id": container.id,
                "port": port,
                "db_type": db_type
            }
        except Exception as e:
            print(f"Failed to start container: {e}")
            return None

    def stop_session(self, container_id):
        """
        Stops a specific container.
        """
        try:
            container = self.client.containers.get(container_id)
            container.stop()
            return True
        except Exception as e:
            print(f"Failed to stop container {container_id}: {e}")
            return False

    def cleanup_old_containers(self, max_age_hours=1):
        """
        Kills containers older than max_age_hours.
        """
        containers = self.client.containers.list(filters={"label": "managed_by=db_learning_platform"})
        now = datetime.utcnow()
        cleanup_count = 0

        for container in containers:
            # Docker returns created time as ISO string
            created_str = container.attrs['Created'][:19]
            created_time = datetime.strptime(created_str, "%Y-%m-%dT%H:%M:%S")
            
            if now - created_time > timedelta(hours=max_age_hours):
                print(f"Cleaning up expired container: {container.name}")
                container.stop()
                cleanup_count += 1
        
        return cleanup_count
