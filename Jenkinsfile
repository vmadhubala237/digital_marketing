// Proposed 6-stage Jenkins CI/CD Pipeline for MARKETMIND AI (AWS ECS Fargate target).
// Note: Infrastructure values (AWS account, ECR registry, ECS cluster/service) must be bound via Jenkins credentials/parameters before execution.
pipeline {
    agent any

    environment {
        AWS_REGION      = "${params.AWS_REGION ?: 'us-east-1'}"
        ECR_REGISTRY    = "${params.ECR_REGISTRY ?: ''}"
        ECS_CLUSTER     = "${params.ECS_CLUSTER ?: 'marketmind-cluster'}"
        ECS_SERVICE_API = "${params.ECS_SERVICE_API ?: 'marketmind-backend-svc'}"
        ECS_SERVICE_WEB = "${params.ECS_SERVICE_WEB ?: 'marketmind-frontend-svc'}"
        APP_HEALTH_URL  = "${params.APP_HEALTH_URL ?: ''}"
        IMAGE_TAG       = "${env.GIT_COMMIT ? env.GIT_COMMIT.take(8) : env.BUILD_NUMBER}"
    }

    stages {
        stage('1. Source Checkout') {
            steps {
                checkout scm
            }
        }

        stage('2. Build & Verify') {
            steps {
                dir('backend') {
                    sh '''
                        python3 -m venv .venv
                        .venv/bin/pip install --upgrade pip
                        .venv/bin/pip install -r requirements.txt
                        .venv/bin/pytest -v
                    '''
                }
                dir('frontend') {
                    sh '''
                        npm ci
                        npm run build
                    '''
                }
            }
        }

        stage('3. Docker Build') {
            steps {
                sh "docker build -t marketmind-backend:${IMAGE_TAG} ./backend"
                sh "docker build -t marketmind-frontend:${IMAGE_TAG} ./frontend"
            }
        }

        stage('4. Push to ECR') {
            when {
                expression { return env.ECR_REGISTRY?.trim() }
            }
            steps {
                sh '''
                    aws ecr get-login-password --region ${AWS_REGION} | docker login --username AWS --password-stdin ${ECR_REGISTRY}
                    docker tag marketmind-backend:${IMAGE_TAG} ${ECR_REGISTRY}/marketmind-backend:${IMAGE_TAG}
                    docker tag marketmind-frontend:${IMAGE_TAG} ${ECR_REGISTRY}/marketmind-frontend:${IMAGE_TAG}
                    docker push ${ECR_REGISTRY}/marketmind-backend:${IMAGE_TAG}
                    docker push ${ECR_REGISTRY}/marketmind-frontend:${IMAGE_TAG}
                '''
            }
        }

        stage('5. Rolling Deploy') {
            when {
                expression { return env.ECR_REGISTRY?.trim() }
            }
            steps {
                sh '''
                    aws ecs update-service --region ${AWS_REGION} --cluster ${ECS_CLUSTER} --service ${ECS_SERVICE_API} --force-new-deployment
                    aws ecs update-service --region ${AWS_REGION} --cluster ${ECS_CLUSTER} --service ${ECS_SERVICE_WEB} --force-new-deployment
                    aws ecs wait services-stable --region ${AWS_REGION} --cluster ${ECS_CLUSTER} --services ${ECS_SERVICE_API} ${ECS_SERVICE_WEB}
                '''
            }
        }

        stage('6. Health Probe') {
            when {
                expression { return env.APP_HEALTH_URL?.trim() }
            }
            steps {
                sh '''
                    curl -fsS --retry 5 --retry-delay 5 "${APP_HEALTH_URL}/api/health"
                '''
            }
        }
    }
}
