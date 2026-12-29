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
        stage('Unit Tests') {
          steps {
            container('maven') {
              sh 'mvn test'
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
    stage('Docker BnP') {
      steps {
        container('kaniko') {
          sh '''
            set -eu

            mkdir -p reports

            /kaniko/executor \
              --dockerfile="$(pwd)/Dockerfile" \
              --context="$(pwd)" \
              --cache=true \
              --destination="docker.io/eloiseschmitt/dso-demo:${GIT_COMMIT}" \
              --tarPath="$(pwd)/image.tar" \
              --force

            ls -lh image.tar
          '''
        }
      }
    }
    stage('Image Analysis') {
      parallel {

        stage('Image Linting') {
          steps {
            container('dockle') {
              sh '''
                set -eu

                dockle --version

                dockle \
                  --input image.tar \
                  --format json \
                  --exit-code 0 \
                  > reports/dockle-report.json
              '''
            }
          }
          post {
            success {
              archiveArtifacts(
                artifacts: 'reports/dockle-report.json',
                fingerprint: true,
                allowEmptyArchive: false
              )
            }
          }
        }

        stage('Image Scan') {
          steps {
            container('trivy') {
              sh '''
                set -eu

                trivy --version

                trivy image \
                  --input image.tar \
                  --scanners vuln \
                  --cache-dir /root/.cache/trivy \
                  --timeout 15m \
                  --format json \
                  --exit-code 0 \
                  --output reports/trivy-report.json
              '''
            }
          }
          post {
            success {
              archiveArtifacts(
                artifacts: 'reports/trivy-report.json',
                fingerprint: true,
                allowEmptyArchive: false
              )
            }
          }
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
