pipeline {
    agent any
    stages {
        stage('Checkout') {
            steps {
                git branch: 'main', url: 'https://github.com/Just-Mirage/iot-monitoring-dashboard.git'
            }
        }
        stage('Install Dependencies') {
            steps {
                sh 'pip install --break-system-packages -r requirements.txt pytest'
            }
        }
        stage('Validate Python Syntax') {
            steps {
                sh 'python3 -m py_compile app.py test_app.py'
            }
        }
        stage('Run Unit Tests') {
            steps {
                sh 'pytest -v'
            }
        }
        stage('Build Docker Image') {
            steps {
                sh 'docker build -t arduino-telemetry:latest .'
            }
        }
        stage('Deploy Container') {
            steps {
                sh '''
                docker rm -f arduino-telemetry || true
                docker run -d --name arduino-telemetry --restart unless-stopped -p 5001:5000 arduino-telemetry:latest
                '''
            }
        }
        stage('Verify Availability') {
            steps {
                sh '''
                sleep 3
                python3 -c "import urllib.request; r = urllib.request.urlopen('http://host.docker.internal:5001/health', timeout=5); assert r.status == 200; print('Telemetry Health Status:', r.status)"
                '''
            }
        }
    }
}