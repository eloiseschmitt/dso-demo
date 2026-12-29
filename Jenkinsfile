pipeline {
  agent {
    kubernetes {
      yamlFile 'build-agent.yaml'
      defaultContainer 'maven'
      idleMinutes 1
    }
  }
  stages {
    stage('Build') {
      parallel {
        stage('Compile') {
          steps {
            container('maven') {
              sh 'mvn compile'
            }
          }
        }
      }
    }
    stage('Static Analysis') {
      parallel {
        stage('Unit Tests') {
          steps {
            container('maven') {
              sh 'mvn test'
            }
          }
        }
        stage('SAST') {
          steps {
            container('maven') {
              sh '''
                set -eu
                test -d target/classes
                mvn -B spotbugs:spotbugs
                test -s target/spotbugsXml.xml
              '''
            }
          }
          post {
            success {
              archiveArtifacts(
                artifacts: 'target/spotbugsXml.xml',
                fingerprint: true,
                allowEmptyArchive: false
              )
            }
          }
        }
        stage('SCA') {
          steps {
            container('maven') {
              withCredentials([
                string(
                  credentialsId: 'nvd-api-key',
                  variable: 'NVD_API_KEY'
                )
              ]) {
                sh '''
                  mvn -B org.owasp:dependency-check-maven:12.2.2:check \
                    -DnvdApiKeyEnvironmentVariable=NVD_API_KEY
                '''
              }
            }
          }
          post {
            always {
              archiveArtifacts(
                artifacts: 'target/dependency-check-report.html',
                fingerprint: true,
                allowEmptyArchive: false
              )
            }
          }
        }
//         stage('OSS License Checker') {
//           steps {
//             container('licensefinder') {
//               sh '''#!/bin/bash --login
//                 set -e
//
//                 rvm use default
//
//                 ruby --version
//                 gem --version
//                 license_finder --version
//                 mvn --version
//
//                 license_finder
//               '''
//             }
//           }
//         }
      }
    }
    stage('Package') {
      parallel {
        stage('Create Jarfile') {
          steps {
            container('maven') {
              sh 'mvn package -DskipTests'
            }
          }
        }
      }
    }
    stage('Generate SBOM') {
      steps {
        container('maven') {
          sh '''
            mvn -B org.cyclonedx:cyclonedx-maven-plugin:2.9.1:makeAggregateBom
          '''
        }
      }
      post {
        success {
          archiveArtifacts(
            artifacts: 'target/bom.xml,target/bom.json',
            fingerprint: true,
            allowEmptyArchive: false
          )
        }
      }
    }
    stage('Docker BnP') {
        steps {
            container('kaniko') {
                sh '''
                    /kaniko/executor \
                        --dockerfile="$(pwd)/Dockerfile" \
                        --context="$(pwd)" \
                        --cache=true \
                        --destination=docker.io/eloiseschmitt/dso-demo:latest \
                        --force
                '''
            }
        }
    }

    stage('Deploy to Dev') {
      steps {
        // TODO
        sh "echo done"
      }
    }
  }
}
